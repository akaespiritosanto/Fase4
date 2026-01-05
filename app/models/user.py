from app import db
from datetime import datetime, timedelta
import secrets
import string

class PassengerSession(db.Model):
    __tablename__ = 'passenger_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey('trips.id'), nullable=False)
    session_token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    global_passenger_number = db.Column(db.Integer, nullable=False, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    joined_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_activity = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    alerts = db.relationship('Alert', backref='passenger_session', lazy=True)
    
    def __init__(self, **kwargs):
        super(PassengerSession, self).__init__(**kwargs)
        if not self.session_token:
            self.session_token = self.generate_session_token()
    
    @staticmethod
    def generate_session_token():
        return secrets.token_urlsafe(32)
    
    @classmethod
    def create_session_with_number(cls, trip_id, global_passenger_number):
        from app.models.trip import Trip
        from app.models.global_passenger import GlobalPassengerNumber
        
        trip = Trip.query.get(trip_id)
        if not trip or trip.status != 'active' or trip.is_full():
            return None
        
        if not GlobalPassengerNumber.is_number_valid(global_passenger_number):
            return None
        
        existing_session = cls.query.filter_by(
            global_passenger_number=global_passenger_number,
            is_active=True
        ).first()
        
        if existing_session:
            return None
        
        session = cls(
            trip_id=trip_id,
            global_passenger_number=global_passenger_number
        )
        
        try:
            db.session.add(session)
            trip.add_passenger()
            db.session.commit()
            return session
        except Exception as e:
            db.session.rollback()
            return None
    
    @classmethod
    def create_session(cls, trip_id):
        from app.models.trip import Trip
        from app.models.global_passenger import GlobalPassengerNumber
        
        trip = Trip.query.get(trip_id)
        if not trip or trip.status != 'active' or trip.is_full():
            return None
        
        global_number = GlobalPassengerNumber.assign_passenger_number(trip_id)
        if not global_number:
            return None
        
        session = cls(
            trip_id=trip_id,
            global_passenger_number=global_number
        )
        
        try:
            db.session.add(session)
            assignment = GlobalPassengerNumber.query.filter_by(
                passenger_number=global_number,
                trip_id=trip_id
            ).first()
            if assignment:
                assignment.passenger_session_id = session.id
            
            trip.add_passenger()
            db.session.commit()
            return session
        except Exception as e:
            db.session.rollback()
            return None
    
    def update_activity(self):
        self.last_activity = datetime.utcnow()
        db.session.commit()
    
    def deactivate(self):
        if self.is_active:
            self.is_active = False
            self.trip.remove_passenger()
            db.session.commit()
            return True
        return False
    
    def is_expired(self, timeout_hours=24):
        expiry_time = self.last_activity + timedelta(hours=timeout_hours)
        return datetime.utcnow() > expiry_time
    
    def get_display_info(self):
        return {
            'passenger_number': self.global_passenger_number,
            'max_passengers': self.trip.max_passengers,
            'trip_code': self.trip.trip_code,
            'joined_at': self.joined_at,
            'is_active': self.is_active
        }
    
    @property
    def passenger_number(self):
        return self.global_passenger_number
    
    def __repr__(self):
        return f'<PassengerSession #{self.global_passenger_number} in {self.trip.trip_code}>'