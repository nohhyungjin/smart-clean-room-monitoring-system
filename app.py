from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from datetime import datetime
import threading
import logging
import os

from database import DatabaseManager
from sensor_simulator import SimulatedSensorReader
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Socket.IO CORS 제한: 환경변수 CORS_ALLOWED_ORIGINS (콤마 구분) 사용, 미설정 시 동일 출처만 허용
cors_env = os.getenv('CORS_ALLOWED_ORIGINS')
if cors_env:
    allowed_origins = [o.strip() for o in cors_env.split(',') if o.strip()]
else:
    allowed_origins = None  # None이면 동일 출처만 허용

socketio = SocketIO(app, cors_allowed_origins=allowed_origins)

# 로깅 설정 (config 사용)
logging.basicConfig(
    level=getattr(logging, str(Config.LOG_LEVEL).upper(), logging.INFO),
    format=Config.LOG_FORMAT
)
logger = logging.getLogger(__name__)

# 전역 객체
db = DatabaseManager()
sim_reader = SimulatedSensorReader(db, socketio)

# 취약한 기본 SECRET_KEY 경고
if app.config.get('SECRET_KEY') in (None, '', 'sensor-dashboard-secret'):
    logger.warning('SECRET_KEY가 기본값으로 설정되어 있습니다. 안전한 랜덤 값으로 환경변수 SECRET_KEY를 설정하세요.')

def format_sensor_data(data):
    """센서 데이터를 웹 형태로 변환"""
    if not data:
        return None
    
    # 알림 상태 확인
    alerts = []
    status = "normal"
    
    # 클린룸 기준 임계값 검사
    if data['co2_ppm'] > 500:
        alerts.append(f"🔴 CO2 농도 높음: {data['co2_ppm']:.1f} ppm (기준: 500ppm 이하)")
        status = "warning"
    
    if data['temperature'] > 25 or data['temperature'] < 20:
        alerts.append(f"🌡️ 온도 범위 벗어남: {data['temperature']:.1f}°C (기준: 20-25°C)")
        status = "warning"
    
    if data['pm2_5'] > 35:  # WHO 기준
        alerts.append(f"💨 미세먼지 높음: {data['pm2_5']:.1f} μg/m³ (기준: 35μg/m³ 이하)")
        status = "warning"
    
    if data['humidity'] > 60 or data['humidity'] < 40:
        alerts.append(f"💧 습도 범위 벗어남: {data['humidity']:.1f}% (기준: 40-60%)")
        status = "warning"
    
    if data['pressure'] < 1000 or data['pressure'] > 1030:
        alerts.append(f"📊 기압 이상: {data['pressure']:.1f} hPa")
        status = "warning"
    
    return {
        'timestamp': data['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
        'co2_ppm': round(data['co2_ppm'], 1),
        'temperature': round(data['temperature'], 1),
        'humidity': round(data['humidity'], 1),
        'pm1_0': round(data['pm1_0'], 1),
        'pm2_5': round(data['pm2_5'], 1),
        'pm10': round(data['pm10'], 1),
        'pressure': round(data['pressure'], 1),
        'altitude': round(data['altitude'], 1),
        'alerts': alerts,
        'status': status
    }

# API 라우트들
@app.route('/')
def index():
    return render_template('dashboard.html')

@app.route('/api/latest')
def get_latest():
    """최신 센서 데이터"""
    data = db.get_latest_data()
    if not data:
        return jsonify({'error': '데이터를 찾을 수 없습니다'}), 404
    return jsonify(format_sensor_data(data))

@app.route('/api/recent')
def get_recent():
    """최근 데이터 (차트용)"""
    hours = int(request.args.get('hours', 24))
    data = db.get_recent_data(hours)
    
    # 만약 최근 24시간 데이터가 없으면 전체 데이터에서 가져오기
    if not data:
        data = db.get_all_data(50)
        logger.info("최근 데이터가 없어 전체 데이터에서 가져옴")
    
    if not data:
        return jsonify([])
    
    formatted_data = []
    for row in data:
        formatted_data.append({
            'timestamp': row['timestamp'].strftime('%m-%d %H:%M'),
            'co2_ppm': round(row['co2_ppm'], 1),
            'temperature': round(row['temperature'], 1),
            'humidity': round(row['humidity'], 1),
            'pm2_5': round(row['pm2_5'], 1),
            'pressure': round(row['pressure'], 1)
        })
    
    return jsonify(formatted_data)

@app.route('/api/alerts')
def get_alerts():
    """현재 알림 상태"""
    latest = db.get_latest_data()
    if latest:
        formatted = format_sensor_data(latest)
        return jsonify({
            'alerts': formatted['alerts'],
            'status': formatted['status'],
            'timestamp': formatted['timestamp']
        })
    return jsonify({'alerts': [], 'status': 'no_data'})

@app.route('/api/stats')
def get_stats():
    """데이터베이스 통계"""
    stats = db.get_stats()
    if not stats:
        return jsonify({'error': '통계를 가져올 수 없습니다'}), 500
    
    return jsonify({
        'total_records': stats['total_records'],
        'latest_timestamp': stats['latest']['timestamp'].strftime('%Y-%m-%d %H:%M:%S') if stats['latest'] else None,
        'oldest_timestamp': stats['oldest']['timestamp'].strftime('%Y-%m-%d %H:%M:%S') if stats['oldest'] else None,
        'database_status': 'connected'
    })
    
@app.route('/api/range')
def get_range_data():
    try:
        start_date = request.args.get("start")
        end_date = request.args.get("end")

        if not start_date or not end_date:
            return jsonify({"success": False, "error": "start, end 파라미터가 필요합니다."}), 400

        # 브라우저 <input type="datetime-local">은 "YYYY-MM-DDTHH:MM" 형태로 오니 보정
        start_date = start_date.replace('T', ' ')
        end_date = end_date.replace('T', ' ')

        # 초가 없으면 ":00" 붙이기 (MySQL DATETIME 호환)
        if len(start_date) == 16:  # YYYY-MM-DD HH:MM
            start_date += ":00"
        if len(end_date) == 16:
            end_date += ":00"

        # 유효성 검사: 시작이 종료보다 이후면 에러
        if start_date > end_date:
            return jsonify({"success": False, "error": "start가 end보다 클 수 없습니다."}), 400

        query = """
            SELECT * FROM sensor_data
            WHERE timestamp BETWEEN %s AND %s
            ORDER BY timestamp ASC
            LIMIT 10000
        """
        rows = db.execute_query(query, (start_date, end_date))

        if not rows:
            return jsonify({"success": True, "count": 0, "data": []})

        data = [format_sensor_data(row) for row in rows]

        return jsonify({
            "success": True,
            "count": len(data),
            "data": data
        })

    except Exception as e:
        logger.error(f"Error in /api/range: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# WebSocket 이벤트
@socketio.on('connect')
def handle_connect():
    client_id = request.sid
    logger.info(f'클라이언트 연결됨: {client_id}')
    
    # 연결 시 최신 데이터와 통계 전송
    latest = db.get_latest_data()
    if latest:
        emit('new_sensor_data', format_sensor_data(latest))
    
    stats = db.get_stats()
    if stats:
        emit('database_stats', {
            'total_records': stats['total_records'],
            'status': 'connected'
        })

@socketio.on('disconnect')
def handle_disconnect():
    client_id = request.sid
    logger.info(f'클라이언트 연결 해제됨: {client_id}')

@socketio.on('request_data')
def handle_data_request():
    """클라이언트가 데이터 요청"""
    latest = db.get_latest_data()
    if latest:
        emit('new_sensor_data', format_sensor_data(latest))

@socketio.on('start_simulation')
def handle_start_simulation():
    """클라이언트에서 시뮬레이션 시작 요청"""
    if not sim_reader.running:
        thread = threading.Thread(target=sim_reader.start_reading)
        thread.daemon = True
        thread.start()
        emit('simulation_status', {'running': True, 'message': '시뮬레이션 시작됨'})
        logger.info("클라이언트 요청으로 시뮬레이션 시작")

@socketio.on('stop_simulation')
def handle_stop_simulation():
    """클라이언트에서 시뮬레이션 중지 요청"""
    sim_reader.stop_reading()
    emit('simulation_status', {'running': False, 'message': '시뮬레이션 중지됨'})
    logger.info("클라이언트 요청으로 시뮬레이션 중지")

def start_simulation():
    """시뮬레이션 데이터 생성 시작"""
    if not sim_reader.running:
        thread = threading.Thread(target=sim_reader.start_reading)
        thread.daemon = True
        thread.start()
        logger.info("자동 시뮬레이션 모드 시작")

# 헬스체크 엔드포인트
@app.route('/health')
def health_check():
    """시스템 상태 확인"""
    try:
        # 데이터베이스 연결 테스트
        test_connection = db.get_connection()
        if test_connection:
            test_connection.close()
            db_status = "healthy"
        else:
            db_status = "error"
        
        latest = db.get_latest_data()
        data_age = None
        if latest:
            data_age = (datetime.now() - latest['timestamp']).total_seconds()
        
        return jsonify({
            'status': 'healthy',
            'database': db_status,
            'latest_data_age_seconds': data_age,
            'simulation_running': sim_reader.running,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500

# 공통 보안 헤더 추가
@app.after_request
def set_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
    # 개발 환경 호환을 위해 HSTS는 HTTPS 연결일 때만 설정
    if request.is_secure:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🏭 스마트 클린룸 모니터링 시스템 v2.0")
    print("="*60)
    
    # 데이터베이스 연결 확인
    try:
        test_conn = db.get_connection()
        if test_conn:
            test_conn.close()
            logger.info("✅ MySQL 데이터베이스 연결 성공")
        else:
            raise Exception("연결 실패")
    except Exception as e:
        logger.error(f"❌ MySQL 연결 실패: {e}")
        print("데이터베이스 설정을 확인해주세요:")
        print(f"  - 호스트: {db.DB_CONFIG['host']}")
        print(f"  - 사용자: {db.DB_CONFIG['user']}")
        print(f"  - 데이터베이스: {db.DB_CONFIG['database']}")
        exit(1)
    
    # 기존 데이터 확인
    stats = db.get_stats()
    if stats and stats['total_records'] > 0:
        logger.info(f"📊 기존 데이터: {stats['total_records']}개 레코드")
        logger.info(f"📅 최신 데이터: {stats['latest']['timestamp']}")
    else:
        logger.info("📋 기존 데이터 없음")
    
    # 시뮬레이션 모드 자동 시작 (주석 해제하면 활성화)
    # start_simulation()
    
    print(f"🌐 웹 대시보드: http://localhost:5000")
    print(f"🔧 헬스체크: http://localhost:5000/health")
    print(f"📡 API 엔드포인트: http://localhost:5000/api/latest")
    print("⚡ 실시간 업데이트 활성화됨")
    print("🛑 Ctrl+C로 종료")
    print("="*60 + "\n")
    
    # 웹 서버 시작
    try:
        socketio.run(app, debug=Config.DEBUG, host=Config.HOST, port=Config.PORT)
    except KeyboardInterrupt:
        logger.info("\n🛑 서버 종료 중...")
        sim_reader.stop_reading()
        logger.info("✅ 정상 종료 완료")