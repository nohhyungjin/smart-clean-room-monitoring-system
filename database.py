import mysql.connector
import logging
import os
from datetime import datetime, timedelta

# 로거 설정
logger = logging.getLogger(__name__)

# MySQL 데이터베이스 설정
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', '1234'),
    'database': os.getenv('DB_NAME', 'cleanroom'),
    'charset': 'utf8mb4',
    'autocommit': True
}

class DatabaseManager:
    def __init__(self):
        self.connection = None
        self.connection_pool = mysql.connector.pooling.MySQLConnectionPool(
            pool_name="sensor_pool",
            pool_size=5,
            pool_reset_session=True,
            **DB_CONFIG
        )
        self.DB_CONFIG = DB_CONFIG
    
    def get_connection(self):
        """커넥션 풀에서 연결 가져오기"""
        try:
            return self.connection_pool.get_connection()
        except mysql.connector.Error as e:
            logger.error(f"데이터베이스 연결 풀 오류: {e}")
            return None
    
    def execute_query(self, query, params=None):
        """쿼리 실행"""
        connection = None
        try:
            connection = self.get_connection()
            if not connection:
                return None
            
            cursor = connection.cursor(dictionary=True)
            cursor.execute(query, params)
            
            if query.strip().upper().startswith('SELECT'):
                result = cursor.fetchall()
            else:
                connection.commit()
                result = cursor.rowcount
            
            cursor.close()
            return result
            
        except mysql.connector.Error as e:
            logger.error(f"쿼리 실행 오류: {e}")
            return None
        finally:
            if connection and connection.is_connected():
                connection.close()
    
    def insert_sensor_data(self, data):
        """센서 데이터 삽입"""
        query = """
        INSERT INTO sensor_data 
        (co2_ppm, temperature, humidity, pm1_0, pm2_5, pm10, pressure, altitude, status)
        VALUES (%(co2_ppm)s, %(temperature)s, %(humidity)s, %(pm1_0)s, 
                %(pm2_5)s, %(pm10)s, %(pressure)s, %(altitude)s, %(status)s)
        """
        result = self.execute_query(query, data)
        if result:
            logger.info(f"센서 데이터 저장 완료: CO2={data['co2_ppm']:.1f}ppm, 온도={data['temperature']:.1f}°C")
        return result
    
    def get_latest_data(self):
        """최신 데이터 가져오기"""
        query = "SELECT * FROM sensor_data ORDER BY timestamp DESC LIMIT 1"
        result = self.execute_query(query)
        return result[0] if result else None
    
    def get_recent_data(self, hours=24):
        """최근 지정된 시간의 데이터 가져오기"""
        query = """
        SELECT * FROM sensor_data 
        WHERE timestamp >= %s 
        ORDER BY timestamp DESC 
        LIMIT 100
        """
        start_time = datetime.now() - timedelta(hours=hours)
        return self.execute_query(query, (start_time,))
    
    def get_all_data(self, limit=100):
        """모든 데이터 가져오기 (테스트용)"""
        query = "SELECT * FROM sensor_data ORDER BY timestamp DESC LIMIT %s"
        return self.execute_query(query, (limit,))
    
    def get_stats(self):
        """데이터베이스 통계"""
        try:
            total_query = "SELECT COUNT(*) as count FROM sensor_data"
            total_result = self.execute_query(total_query)
            total_records = total_result[0]['count'] if total_result else 0
            
            latest = self.get_latest_data()
            
            oldest_query = "SELECT * FROM sensor_data ORDER BY timestamp ASC LIMIT 1"
            oldest_result = self.execute_query(oldest_query)
            oldest = oldest_result[0] if oldest_result else None
            
            return {
                'total_records': total_records,
                'latest': latest,
                'oldest': oldest
            }
        except Exception as e:
            logger.error(f"통계 조회 오류: {e}")
            return None