import random
import time
import logging

logger = logging.getLogger(__name__)

class SimulatedSensorReader:
    def __init__(self, database_manager, socketio):
        self.db = database_manager
        self.socketio = socketio
        self.running = False
        self.base_values = {
            'co2_ppm': 450,
            'temperature': 23.5,
            'humidity': 50,
            'pm1_0': 15,
            'pm2_5': 18,
            'pm10': 22,
            'pressure': 1013,
            'altitude': 126
        }
    
    def generate_realistic_data(self):
        """더 현실적인 시뮬레이션 데이터 생성"""
        # 기준값에서 약간의 변화 추가
        data = {}
        for key, base_val in self.base_values.items():
            if key == 'co2_ppm':
                variation = random.uniform(-20, 30)
            elif key == 'temperature':
                variation = random.uniform(-1.5, 2.0)
            elif key == 'humidity':
                variation = random.uniform(-8, 12)
            elif key in ['pm1_0', 'pm2_5', 'pm10']:
                variation = random.uniform(-5, 8)
            elif key == 'pressure':
                variation = random.uniform(-3, 3)
            else:  # altitude
                variation = random.uniform(-2, 2)
            
            data[key] = round(base_val + variation, 1)
        
        # 때때로 이상값 생성 (알림 테스트용)
        if random.random() < 0.1:  # 10% 확률
            anomaly_type = random.choice(['co2', 'temp', 'humidity', 'pm'])
            if anomaly_type == 'co2':
                data['co2_ppm'] = random.uniform(520, 600)
            elif anomaly_type == 'temp':
                data['temperature'] = random.choice([18.5, 27.5])
            elif anomaly_type == 'humidity':
                data['humidity'] = random.choice([35, 70])
            elif anomaly_type == 'pm':
                data['pm2_5'] = random.uniform(40, 60)
        
        data['status'] = 'normal'
        return data
    
    def start_reading(self):
        """시뮬레이션 시작"""
        self.running = True
        logger.info("🤖 시뮬레이션 모드 시작 - 60초마다 새 데이터 생성")
        
        while self.running:
            data = self.generate_realistic_data()
            
            # 데이터베이스에 저장
            if self.db.insert_sensor_data(data):
                # 웹소켓으로 실시간 전송
                latest = self.db.get_latest_data()
                if latest:
                    from app import format_sensor_data  # 순환 import 방지
                    formatted_data = format_sensor_data(latest)
                    self.socketio.emit('new_sensor_data', formatted_data)
                    logger.info(f"실시간 데이터 전송: {formatted_data['timestamp']}")
            
            time.sleep(60)  # 60초마다 데이터 생성
    
    def stop_reading(self):
        """시뮬레이션 중지"""
        self.running = False
        logger.info("시뮬레이션 모드 종료")