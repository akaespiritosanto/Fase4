from app import db
from datetime import datetime
from enum import Enum

class AlertType(Enum):
    STOP_REQUEST = 'stop_request'
    EMERGENCY = 'emergency'
    VOTE = 'vote'
    LOST_FOUND = 'lost_found'
    MESSAGE = 'message'

class AlertStatus(Enum):
    PENDING = 'pending'
    ACKNOWLEDGED = 'acknowledged'
    RESOLVED = 'resolved'
    CANCELLED = 'cancelled'

class AlertPriority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    EMERGENCY = 4

class Alert(db.Model):
    __tablename__ = 'alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey('trips.id'), nullable=False)
    passenger_session_id = db.Column(db.Integer, db.ForeignKey('passenger_sessions.id'), nullable=False)
    
    alert_type = db.Column(db.Enum(AlertType), nullable=False)
    alert_subtype = db.Column(db.String(50), nullable=True)
    priority = db.Column(db.Enum(AlertPriority), nullable=False, default=AlertPriority.MEDIUM)
    
    message = db.Column(db.Text, nullable=True)
    custom_message = db.Column(db.Text, nullable=True)
    
    status = db.Column(db.Enum(AlertStatus), nullable=False, default=AlertStatus.PENDING)
    emergency_services_notified = db.Column(db.Boolean, nullable=False, default=False)
    
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    
    extra_data = db.Column(db.JSON, nullable=True)
    
    @classmethod
    def create_alert(cls, trip_id, passenger_session_id, alert_type, alert_subtype=None, 
                    message=None, custom_message=None, priority=AlertPriority.MEDIUM, 
                    emergency_services=False, extra_data=None):
        if isinstance(alert_type, str):
            try:
                alert_type = AlertType(alert_type)
            except ValueError:
                return None
        
        if isinstance(priority, int):
            try:
                priority = AlertPriority(priority)
            except ValueError:
                priority = AlertPriority.MEDIUM
        
        alert = cls(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=alert_type,
            alert_subtype=alert_subtype,
            message=message,
            custom_message=custom_message,
            priority=priority,
            emergency_services_notified=emergency_services,
            extra_data=extra_data or {}
        )
        
        try:
            db.session.add(alert)
            db.session.commit()
            return alert
        except Exception as e:
            db.session.rollback()
            return None
    
    @classmethod
    def create_stop_request(cls, trip_id, passenger_session_id, reason, custom_reason=None):
        reason_map = {
            'wc': 'Necessidade WC',
            'cafe': 'Pausa para café',
            'saude': 'Situação de saúde',
            'outro': custom_reason or 'Outro motivo'
        }
        
        message = reason_map.get(reason, custom_reason or 'Solicitação de parada')
        
        return cls.create_alert(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=AlertType.STOP_REQUEST,
            alert_subtype=reason,
            message=message,
            custom_message=custom_reason if reason == 'outro' else None,
            priority=AlertPriority.MEDIUM
        )
    
    @classmethod
    def create_emergency_alert(cls, trip_id, passenger_session_id, emergency_type, 
                              custom_reason=None, notify_112=False):
        emergency_map = {
            'saude_grave': 'Problema de saúde grave',
            'passageiro_caido': 'Passageiro caído / imobilizado',
            'avaria_perigosa': 'Avaria perigosa / possível acidente',
            'briga': 'Briga / agressão',
            'outro': custom_reason or 'Emergência'
        }
        
        message = emergency_map.get(emergency_type, custom_reason or 'Situação de emergência')
        
        return cls.create_alert(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=AlertType.EMERGENCY,
            alert_subtype=emergency_type,
            message=message,
            custom_message=custom_reason if emergency_type == 'outro' else None,
            priority=AlertPriority.EMERGENCY,
            emergency_services=notify_112,
            extra_data={'notify_112': notify_112}
        )
    
    @classmethod
    def create_vote(cls, trip_id, passenger_session_id, vote_topic, vote_option, comment=None):
        return cls.create_alert(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=AlertType.VOTE,
            alert_subtype=vote_topic,
            message=f'Voto: {vote_option}',
            custom_message=comment,
            priority=AlertPriority.LOW,
            extra_data={'vote_topic': vote_topic, 'vote_option': vote_option}
        )
    
    @classmethod
    def create_lost_found(cls, trip_id, passenger_session_id, item_type, description, is_lost=True):
        action = 'Perdido' if is_lost else 'Encontrado'
        message = f'{action}: {description}'
        
        return cls.create_alert(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=AlertType.LOST_FOUND,
            alert_subtype=item_type,
            message=message,
            custom_message=description,
            priority=AlertPriority.LOW,
            extra_data={'is_lost': is_lost, 'item_type': item_type}
        )
    
    @classmethod
    def create_message(cls, trip_id, passenger_session_id, message_text, message_type='general'):
        return cls.create_alert(
            trip_id=trip_id,
            passenger_session_id=passenger_session_id,
            alert_type=AlertType.MESSAGE,
            alert_subtype=message_type,
            message=message_text,
            priority=AlertPriority.LOW
        )
    
    def acknowledge(self):
        if self.status == AlertStatus.PENDING:
            self.status = AlertStatus.ACKNOWLEDGED
            self.acknowledged_at = datetime.utcnow()
            db.session.commit()
            return True
        return False
    
    def resolve(self):
        if self.status in [AlertStatus.PENDING, AlertStatus.ACKNOWLEDGED]:
            self.status = AlertStatus.RESOLVED
            self.resolved_at = datetime.utcnow()
            db.session.commit()
            return True
        return False
    
    def cancel(self):
        if self.status == AlertStatus.PENDING:
            self.status = AlertStatus.CANCELLED
            db.session.commit()
            return True
        return False
    
    def get_display_info(self):
        return {
            'id': self.id,
            'type': self.alert_type.value,
            'subtype': self.alert_subtype,
            'message': self.message,
            'custom_message': self.custom_message,
            'priority': self.priority.value,
            'status': self.status.value,
            'passenger_number': self.passenger_session.passenger_number,
            'trip_code': self.trip.trip_code,
            'created_at': self.created_at,
            'acknowledged_at': self.acknowledged_at,
            'resolved_at': self.resolved_at,
            'emergency_services': self.emergency_services_notified
        }
    
    def is_emergency(self):
        return self.alert_type == AlertType.EMERGENCY or self.priority == AlertPriority.EMERGENCY
    
    def __repr__(self):
        return f'<Alert {self.alert_type.value} from passenger #{self.passenger_session.passenger_number}>'