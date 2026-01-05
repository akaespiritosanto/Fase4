from app import create_app, db
from app.models.trip import Trip
from app.models.user import PassengerSession
from app.models.alert import Alert
from app.models.global_passenger import GlobalPassengerNumber
import os

def init_database():
    app = create_app('development')
    
    with app.app_context():
        print("Creating database tables...")
        
        db.drop_all()
        db.create_all()
        
        print("Tables created successfully!")
        
        print("Creating sample trips...")
        
        trip1 = Trip.create_trip(max_passengers=20)
        if trip1:
            trip1.trip_code = 'DEMO01'
            db.session.commit()
            print(f"Created trip: {trip1.trip_code} (ID: {trip1.id})")
            
            print("Creating sample passenger numbers...")
            for i in range(1, 6):
                passenger_number = GlobalPassengerNumber.assign_passenger_number(trip1.id)
                if passenger_number:
                    print(f"  - Assigned passenger number: {passenger_number}")
        
        trip2 = Trip.create_trip(max_passengers=15)
        if trip2:
            trip2.trip_code = 'TEST01'
            db.session.commit()
            print(f"Created trip: {trip2.trip_code} (ID: {trip2.id})")
            
            for i in range(1, 4):
                passenger_number = GlobalPassengerNumber.assign_passenger_number(trip2.id)
                if passenger_number:
                    print(f"  - Assigned passenger number: {passenger_number}")
        
        print("\nDatabase initialization complete!")
        print("\nTest passenger numbers:")
        print("- Trip DEMO01: Use passenger numbers 1, 2, 3, 4, or 5")
        print("- Trip TEST01: Use passenger numbers 6, 7, or 8")
        print("\nPassengers can login with their assigned numbers.")
        print("Any new passenger number will be automatically created when used.")

def show_database_info():
    app = create_app('development')
    
    with app.app_context():
        print("=== ILHA FROTA Database Information ===\n")
        
        trips = Trip.query.all()
        print(f"Active Trips ({len(trips)}):")
        for trip in trips:
            active_passengers = trip.get_active_passengers()
            print(f"  - {trip.trip_code}: {active_passengers}/{trip.max_passengers} passengers ({trip.status})")
        
        assignments = GlobalPassengerNumber.query.order_by(GlobalPassengerNumber.passenger_number).all()
        print(f"\nPassenger Number Assignments ({len(assignments)}):")
        for assignment in assignments:
            trip = Trip.query.get(assignment.trip_id)
            status = "Used" if assignment.is_used else "Available"
            print(f"  - #{assignment.passenger_number}: Trip {trip.trip_code if trip else 'Unknown'} ({status})")
        
        sessions = PassengerSession.query.filter_by(is_active=True).all()
        print(f"\nActive Passenger Sessions ({len(sessions)}):")
        for session in sessions:
            print(f"  - Passenger #{session.global_passenger_number} in {session.trip.trip_code}")
        
        alerts = Alert.query.order_by(Alert.created_at.desc()).limit(10).all()
        print(f"\nRecent Alerts ({len(alerts)}):")
        for alert in alerts:
            print(f"  - {alert.alert_type.value}: {alert.message[:50]}... ({alert.status.value})")

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'info':
        show_database_info()
    else:
        init_database()