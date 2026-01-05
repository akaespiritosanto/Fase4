from app import db
from datetime import datetime

class GlobalPassengerNumber(db.Model):
    __tablename__ = 'global_passenger_numbers'
    
    id = db.Column(db.Integer, primary_key=True)
    passenger_number = db.Column(db.Integer, unique=True, nullable=False, index=True)
    trip_id = db.Column(db.Integer, db.ForeignKey('trips.id'), nullable=False)
    passenger_session_id = db.Column(db.Integer, db.ForeignKey('passenger_sessions.id'), nullable=True)
    assigned_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_used = db.Column(db.Boolean, nullable=False, default=False)
    
    @classmethod
    def get_next_passenger_number(cls):
        last_number = cls.query.order_by(cls.passenger_number.desc()).first()
        
        if last_number:
            return last_number.passenger_number + 1
        else:
            return 1
    
    @classmethod
    def assign_passenger_number(cls, trip_id, passenger_session_id=None):
        next_number = cls.get_next_passenger_number()
        
        assignment = cls(
            passenger_number=next_number,
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            is_used=True
        )
        
        try:
            db.session.add(assignment)
            db.session.commit()
            return next_number
        except Exception as e:
            db.session.rollback()
            return None
    
    @classmethod
    def assign_specific_passenger_number(cls, passenger_number, trip_id, passenger_session_id=None):
        existing = cls.query.filter_by(passenger_number=passenger_number).first()
        if existing:
            return None
        
        assignment = cls(
            passenger_number=passenger_number,
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            is_used=True
        )
        
        try:
            db.session.add(assignment)
            db.session.commit()
            return passenger_number
        except Exception as e:
            db.session.rollback()
            return None
    
    @classmethod
    def is_number_valid(cls, passenger_number):
        return cls.query.filter_by(
            passenger_number=passenger_number,
            is_used=True
        ).first() is not None
    
    @classmethod
    def get_passenger_info(cls, passenger_number):
        assignment = cls.query.filter_by(
            passenger_number=passenger_number,
            is_used=True
        ).first()
        
        if assignment:
            return {
                'passenger_number': assignment.passenger_number,
                'trip_id': assignment.trip_id,
                'passenger_session_id': assignment.passenger_session_id,
                'assigned_at': assignment.assigned_at
            }
        return None
    
    def __repr__(self):
        return f'<GlobalPassengerNumber #{self.passenger_number} for trip {self.trip_id}>'