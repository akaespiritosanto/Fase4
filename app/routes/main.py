from flask import Blueprint, render_template, session, redirect, url_for, flash
from app.models.trip import Trip
from app.models.user import PassengerSession
from functools import wraps

main_bp = Blueprint('main', __name__)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'passenger_session_id' not in session:
            flash('Você precisa fazer login primeiro.', 'error')
            return redirect(url_for('auth.login'))
        
        passenger_session = PassengerSession.query.get(session['passenger_session_id'])
        if not passenger_session or not passenger_session.is_active:
            session.clear()
            flash('Sua sessão expirou. Faça login novamente.', 'error')
            return redirect(url_for('auth.login'))
        
        return f(*args, **kwargs)
    return decorated_function

@main_bp.route('/')
def index():
    if 'seen_splash' not in session:
        session['seen_splash'] = True
        return render_template('splash.html')
    
    if 'passenger_session_id' in session:
        return redirect(url_for('main.menu'))
    
    return redirect(url_for('auth.login'))

@main_bp.route('/splash')
def splash():
    return render_template('splash.html')

@main_bp.route('/menu')
@login_required
def menu():
    trip = Trip.query.get(session['trip_id'])
    passenger_number = session.get('passenger_number', 1)
    
    context = {
        'trip': trip,
        'passenger_number': passenger_number,
        'max_passengers': trip.max_passengers if trip else 20,
        'bluetooth_status': 'ligado',
    }
    
    return render_template('main/menu.html', **context)