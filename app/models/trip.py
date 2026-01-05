from app import db
from datetime import datetime
import string
import random

class Trip(db.Model):
    __tablename__ = 'trips'
    
    id = db.Column(db.Integer, primary_key=True)
    trip_code = db.Column(db.String(10), unique=True, nullable=False, index=True)
    driver_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default='active')
    max_passengers = db.Column(db.Integer, nullable=False, default=20)
    current_passengers = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    passenger_sessions = db.relationship('PassengerSession', backref='trip', lazy=True, cascade='all, delete-orphan')
    alerts = db.relationship('Alert', backref='trip', lazy=True, cascade='all, delete-orphan')
    
    def __init__(self, **kwargs):
        super(Trip, self).__init__(**kwargs)
        if not self.trip_code:
            self.trip_code = self.generate_trip_code()
    
    @staticmethod
    def generate_trip_code():
        letters = ''.join(random.choices(string.ascii_uppercase, k=2))
        numbers = ''.join(random.choices(string.digits, k=2))
        code = letters + numbers
        
        while Trip.query.filter_by(trip_code=code).first():
            letters = ''.join(random.choices(string.ascii_uppercase, k=2))
            numbers = ''.join(random.choices(string.digits, k=2))
            code = letters + numbers
        
        return code
    
    @classmethod
    def create_trip(cls, max_passengers=20, driver_id=None):
        trip = cls(
            max_passengers=max_passengers,
            driver_id=driver_id,
            status='active'
        )
        
        try:
            db.session.add(trip)
            db.session.commit()
            return trip
        except Exception as e:
            db.session.rollback()
            return None
    
    def is_full(self):
        return self.current_passengers >= self.max_passengers
    
    def add_passenger(self):
        if not self.is_full():
            self.current_passengers += 1
            self.updated_at = datetime.utcnow()
            return True
        return False
    
    def remove_passenger(self):
        if self.current_passengers > 0:
            self.current_passengers -= 1
            self.updated_at = datetime.utcnow()
            return True
        return False
    
    def get_active_passengers(self):
        from app.models.user import PassengerSession
        return PassengerSession.query.filter_by(
            trip_id=self.id,
            is_active=True
        ).count()
    
    def __repr__(self):
        return f'<Trip {self.trip_code}: {self.current_passengers}/{self.max_passengers} passengers>'