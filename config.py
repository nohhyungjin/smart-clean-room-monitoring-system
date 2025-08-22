import os
from datetime import timedelta

class Config:
    """애플리케이션 기본 설정"""
    SECRET_KEY = os.getenv('SECRET_KEY', 'sensor-dashboard-secret')
    
    # 데이터베이스 설정
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', '1234'),
        'database': os.getenv('DB_NAME', 'cleanroom'),
        'charset': 'utf8mb4',
        'autocommit': True
    }
    
    # 센서 임계값 설정
    SENSOR_THRESHOLDS = {
        'co2_ppm': {'max': 500, 'unit': 'ppm'},
        'temperature': {'min': 20, 'max': 25, 'unit': '°C'},
        'humidity': {'min': 40, 'max': 60, 'unit': '%'},
        'pm2_5': {'max': 35, 'unit': 'μg/m³'},
        'pressure': {'min': 1000, 'max': 1030, 'unit': 'hPa'}
    }
    
    # 시뮬레이션 설정
    SIMULATION_CONFIG = {
        'interval_seconds': 60,
        'anomaly_probability': 0.1,  # 10% 확률로 이상값 생성
        'base_values': {
            'co2_ppm': 450,
            'temperature': 23.5,
            'humidity': 50,
            'pm1_0': 15,
            'pm2_5': 18,
            'pm10': 22,
            'pressure': 1013,
            'altitude': 126
        }
    }
    
    # 로깅 설정
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # 웹서버 설정
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', 5000))
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

class DevelopmentConfig(Config):
    """개발 환경 설정"""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'

class ProductionConfig(Config):
    """프로덕션 환경 설정"""
    DEBUG = False
    LOG_LEVEL = 'WARNING'

# 환경별 설정 매핑
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}