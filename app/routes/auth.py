from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from app.models.trip import Trip
from app.models.user import PassengerSession
from app.models.global_passenger import GlobalPassengerNumber
from app import db, limiter
import re
from functools import wraps

auth_bp = Blueprint('auth', __name__)

def validate_passenger_number(passenger_number):
    if not passenger_number or not isinstance(passenger_number, str):
        return None
    
    passenger_number = passenger_number.strip()
    
    if not re.match(r'^\d+$', passenger_number):
        return None
    
    try:
        return int(passenger_number)
    except ValueError:
        return None

@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    if request.method == 'POST':
        passenger_number_str = request.form.get('passenger_number', '')
        
        passenger_number = validate_passenger_number(passenger_number_str)
        if not passenger_number:
            current_app.logger.warning(f'Invalid passenger number format attempted from {request.remote_addr}')
            flash('Número de passageiro inválido. Use apenas números.', 'error')
            return render_template('auth/login.html')
        
        try:
            passenger_info = GlobalPassengerNumber.get_passenger_info(passenger_number)
            
            if not passenger_info:
                trip = Trip.query.filter_by(status='active').first()
                if not trip:
                    trip = Trip.create_trip(max_passengers=50)
                    if trip:
                        trip.trip_code = 'AUTO01'
                        db.session.commit()
                
                if trip:
                    assigned_number = GlobalPassengerNumber.assign_specific_passenger_number(passenger_number, trip.id)
                    if assigned_number:
                        passenger_info = GlobalPassengerNumber.get_passenger_info(passenger_number)
                
        except Exception as e:
            current_app.logger.error(f'Database error during passenger lookup: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('auth/login.html')
        
        if not passenger_info:
            current_app.logger.info(f'Failed to create passenger number: {passenger_number} from {request.remote_addr}')
            flash('Erro ao criar número de passageiro. Tente novamente.', 'error')
            return render_template('auth/login.html')
        
        trip = Trip.query.get(passenger_info['trip_id'])
        if not trip or trip.status != 'active':
            current_app.logger.info(f'Passenger {passenger_number} tried to join inactive trip')
            flash('A viagem associada ao seu número não está ativa.', 'error')
            return render_template('auth/login.html')
        
        existing_session = PassengerSession.query.filter_by(
            global_passenger_number=passenger_number,
            is_active=True
        ).first()
        
        if existing_session:
            session['passenger_session_id'] = existing_session.id
            session['trip_id'] = existing_session.trip_id
            session['passenger_number'] = existing_session.global_passenger_number
            session['max_passengers'] = trip.max_passengers
            session.permanent = True
            
            existing_session.update_activity()
            current_app.logger.info(f'Passenger #{passenger_number} reconnected to trip {trip.trip_code}')
            flash(f'Bem-vindo de volta! Você é o passageiro #{passenger_number}', 'success')
            return redirect(url_for('main.menu'))
        
        try:
            passenger_session = PassengerSession.create_session_with_number(trip.id, passenger_number)
        except Exception as e:
            current_app.logger.error(f'Error creating passenger session: {e}')
            flash('Erro ao criar sessão. Tente novamente.', 'error')
            return render_template('auth/login.html')
        
        if passenger_session:
            session['passenger_session_id'] = passenger_session.id
            session['trip_id'] = trip.id
            session['passenger_number'] = passenger_session.global_passenger_number
            session['max_passengers'] = trip.max_passengers
            session.permanent = True
            
            current_app.logger.info(f'Passenger #{passenger_number} joined trip {trip.trip_code}')
            flash(f'Bem-vindo! Você é o passageiro #{passenger_number}', 'success')
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao criar sessão. Tente novamente.', 'error')
    
    return render_template('auth/login.html')

@auth_bp.route('/logout')
def logout():
    passenger_session_id = session.get('passenger_session_id')
    
    if passenger_session_id:
        try:
            passenger_session = PassengerSession.query.get(passenger_session_id)
            
            if passenger_session:
                passenger_session.deactivate()
                current_app.logger.info(f'Passenger session {passenger_session_id} deactivated')
        except Exception as e:
            current_app.logger.error(f'Error during logout: {e}')
    
    session.clear()
    flash('Você saiu da viagem com sucesso.', 'info')
    return redirect(url_for('auth.login'))