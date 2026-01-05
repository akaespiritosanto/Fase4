from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from app.models.alert import Alert, AlertType, AlertPriority
from app.models.trip import Trip
from app.models.user import PassengerSession
from app.routes.main import login_required
from app import db, limiter
import re
from datetime import datetime, timedelta

alerts_bp = Blueprint('alerts', __name__)

def validate_text_input(text, max_length=500, min_length=1):
    if not text or not isinstance(text, str):
        return None
    
    text = text.strip()
    
    if len(text) < min_length or len(text) > max_length:
        return None
    
    if not re.match(r'^[a-zA-ZÀ-ÿ0-9\s\.,!?\-\(\)]+$', text):
        return None
    
    return text

def check_alert_rate_limit(passenger_session_id, alert_type, minutes=5, max_alerts=3):
    try:
        cutoff_time = datetime.utcnow() - timedelta(minutes=minutes)
        
        recent_alerts = Alert.query.filter(
            Alert.passenger_session_id == passenger_session_id,
            Alert.alert_type == alert_type,
            Alert.created_at >= cutoff_time
        ).count()
        
        return recent_alerts < max_alerts
    except Exception as e:
        current_app.logger.error(f'Error checking alert rate limit: {e}')
        return True

@alerts_bp.route('/stop-request', methods=['GET', 'POST'])
@login_required
@limiter.limit("5 per minute")
def stop_request():
    if request.method == 'POST':
        reason = request.form.get('reason', '').strip()
        custom_reason = request.form.get('custom_reason', '').strip()
        
        valid_reasons = ['banheiro', 'alimentacao', 'medicamento', 'emergencia', 'outro']
        if not reason or reason not in valid_reasons:
            flash('Por favor, selecione um motivo válido para a parada.', 'error')
            return render_template('alerts/stop_request.html')
        
        if reason == 'outro':
            custom_reason = validate_text_input(custom_reason, max_length=200, min_length=3)
            if not custom_reason:
                flash('Por favor, descreva o motivo da parada (3-200 caracteres, apenas letras, números e pontuação básica).', 'error')
                return render_template('alerts/stop_request.html')
        else:
            custom_reason = None
        
        passenger_session_id = session['passenger_session_id']
        if not check_alert_rate_limit(passenger_session_id, AlertType.STOP_REQUEST):
            current_app.logger.warning(f'Rate limit exceeded for stop requests by passenger {passenger_session_id}')
            flash('Você está enviando muitas solicitações. Aguarde alguns minutos.', 'error')
            return render_template('alerts/stop_request.html')
        
        try:
            alert = Alert.create_stop_request(
                trip_id=session['trip_id'],
                passenger_session_id=passenger_session_id,
                reason=reason,
                custom_reason=custom_reason
            )
        except Exception as e:
            current_app.logger.error(f'Error creating stop request: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('alerts/stop_request.html')
        
        if alert:
            try:
                passenger_session = PassengerSession.query.get(passenger_session_id)
                if passenger_session:
                    passenger_session.update_activity()
            except Exception as e:
                current_app.logger.error(f'Error updating passenger activity: {e}')
            
            current_app.logger.info(f'Stop request created by passenger {passenger_session_id}: {reason}')
            flash('Solicitação de parada enviada ao motorista!', 'success')
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao enviar solicitação. Tente novamente.', 'error')
    
    return render_template('alerts/stop_request.html')

@alerts_bp.route('/emergency', methods=['GET', 'POST'])
@login_required
@limiter.limit("3 per minute")
def emergency():
    if request.method == 'POST':
        emergency_type = request.form.get('emergency_type', '').strip()
        custom_reason = request.form.get('custom_reason', '').strip()
        alert_target = request.form.get('alert_target', 'driver')
        
        valid_types = ['medica', 'acidente', 'violencia', 'incendio', 'outro']
        if not emergency_type or emergency_type not in valid_types:
            flash('Por favor, selecione um tipo de emergência válido.', 'error')
            return render_template('alerts/emergency.html')
        
        if alert_target not in ['driver', '112']:
            alert_target = 'driver'
        
        if emergency_type == 'outro':
            custom_reason = validate_text_input(custom_reason, max_length=300, min_length=5)
            if not custom_reason:
                flash('Por favor, descreva a emergência (5-300 caracteres, apenas letras, números e pontuação básica).', 'error')
                return render_template('alerts/emergency.html')
        else:
            custom_reason = None
        
        passenger_session_id = session['passenger_session_id']
        if not check_alert_rate_limit(passenger_session_id, AlertType.EMERGENCY, minutes=10, max_alerts=2):
            current_app.logger.warning(f'Rate limit exceeded for emergency alerts by passenger {passenger_session_id}')
            flash('Muitos alertas de emergência. Se for uma emergência real, contacte diretamente o 112.', 'error')
            return render_template('alerts/emergency.html')
        
        notify_112 = (alert_target == '112')
        
        try:
            alert = Alert.create_emergency_alert(
                trip_id=session['trip_id'],
                passenger_session_id=passenger_session_id,
                emergency_type=emergency_type,
                custom_reason=custom_reason,
                notify_112=notify_112
            )
        except Exception as e:
            current_app.logger.error(f'Error creating emergency alert: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('alerts/emergency.html')
        
        if alert:
            try:
                passenger_session = PassengerSession.query.get(passenger_session_id)
                if passenger_session:
                    passenger_session.update_activity()
            except Exception as e:
                current_app.logger.error(f'Error updating passenger activity: {e}')
            
            current_app.logger.critical(f'EMERGENCY ALERT created by passenger {passenger_session_id}: {emergency_type}, notify_112: {notify_112}')
            
            if notify_112:
                flash('EMERGÊNCIA: Alerta enviado ao motorista e serviços de emergência (112)!', 'emergency')
            else:
                flash('EMERGÊNCIA: Alerta enviado ao motorista!', 'emergency')
            
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao enviar alerta de emergência. Tente novamente.', 'error')
    
    return render_template('alerts/emergency.html')

@alerts_bp.route('/vote', methods=['GET', 'POST'])
@login_required
@limiter.limit("10 per minute")
def vote():
    if request.method == 'POST':
        vote_topic = request.form.get('vote_topic', '').strip()
        vote_option = request.form.get('vote_option', '').strip()
        comment = request.form.get('comment', '').strip()
        
        valid_topics = ['parada_extra', 'rota_alternativa', 'temperatura', 'musica', 'outro']
        valid_options = ['sim', 'nao', 'talvez']
        
        if not vote_topic or vote_topic not in valid_topics:
            flash('Por favor, selecione um tópico de votação válido.', 'error')
            return render_template('alerts/vote.html')
        
        if not vote_option or vote_option not in valid_options:
            flash('Por favor, selecione uma opção de voto válida.', 'error')
            return render_template('alerts/vote.html')
        
        if comment:
            comment = validate_text_input(comment, max_length=200, min_length=0)
            if comment is None:
                flash('Comentário inválido. Use apenas letras, números e pontuação básica (máximo 200 caracteres).', 'error')
                return render_template('alerts/vote.html')
        
        passenger_session_id = session['passenger_session_id']
        if not check_alert_rate_limit(passenger_session_id, AlertType.VOTE, minutes=10, max_alerts=5):
            current_app.logger.warning(f'Rate limit exceeded for votes by passenger {passenger_session_id}')
            flash('Você está votando muito frequentemente. Aguarde alguns minutos.', 'error')
            return render_template('alerts/vote.html')
        
        try:
            alert = Alert.create_vote(
                trip_id=session['trip_id'],
                passenger_session_id=passenger_session_id,
                vote_topic=vote_topic,
                vote_option=vote_option,
                comment=comment if comment else None
            )
        except Exception as e:
            current_app.logger.error(f'Error creating vote: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('alerts/vote.html')
        
        if alert:
            try:
                passenger_session = PassengerSession.query.get(passenger_session_id)
                if passenger_session:
                    passenger_session.update_activity()
            except Exception as e:
                current_app.logger.error(f'Error updating passenger activity: {e}')
            
            current_app.logger.info(f'Vote created by passenger {passenger_session_id}: {vote_topic} - {vote_option}')
            flash('Seu voto foi registrado!', 'success')
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao registrar voto. Tente novamente.', 'error')
    
    return render_template('alerts/vote.html')

@alerts_bp.route('/lost-found', methods=['GET', 'POST'])
@login_required
@limiter.limit("5 per minute")
def lost_found():
    if request.method == 'POST':
        action = request.form.get('action', '').strip()
        item_type = request.form.get('item_type', '').strip()
        description = request.form.get('description', '').strip()
        
        if not action or action not in ['lost', 'found']:
            flash('Por favor, selecione se o item foi perdido ou encontrado.', 'error')
            return render_template('alerts/lost_found.html')
        
        valid_item_types = ['documento', 'eletronico', 'roupa', 'acessorio', 'medicamento', 'outro']
        if item_type and item_type not in valid_item_types:
            item_type = 'outro'
        
        description = validate_text_input(description, max_length=300, min_length=3)
        if not description:
            flash('Por favor, descreva o item (3-300 caracteres, apenas letras, números e pontuação básica).', 'error')
            return render_template('alerts/lost_found.html')
        
        passenger_session_id = session['passenger_session_id']
        if not check_alert_rate_limit(passenger_session_id, AlertType.LOST_FOUND, minutes=5, max_alerts=3):
            current_app.logger.warning(f'Rate limit exceeded for lost/found by passenger {passenger_session_id}')
            flash('Você está reportando muitos itens. Aguarde alguns minutos.', 'error')
            return render_template('alerts/lost_found.html')
        
        try:
            alert = Alert.create_lost_found(
                trip_id=session['trip_id'],
                passenger_session_id=passenger_session_id,
                item_type=item_type or 'outro',
                description=description,
                is_lost=(action == 'lost')
            )
        except Exception as e:
            current_app.logger.error(f'Error creating lost/found alert: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('alerts/lost_found.html')
        
        if alert:
            try:
                passenger_session = PassengerSession.query.get(passenger_session_id)
                if passenger_session:
                    passenger_session.update_activity()
            except Exception as e:
                current_app.logger.error(f'Error updating passenger activity: {e}')
            
            action_text = 'perdido' if action == 'lost' else 'encontrado'
            current_app.logger.info(f'Lost/found item reported by passenger {passenger_session_id}: {action} - {description[:50]}')
            flash(f'Item {action_text} reportado com sucesso!', 'success')
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao reportar item. Tente novamente.', 'error')
    
    return render_template('alerts/lost_found.html')

@alerts_bp.route('/message', methods=['GET', 'POST'])
@login_required
@limiter.limit("8 per minute")
def message():
    if request.method == 'POST':
        message_text = request.form.get('message_text', '').strip()
        message_type = request.form.get('message_type', 'general').strip()
        
        message_text = validate_text_input(message_text, max_length=500, min_length=1)
        if not message_text:
            flash('Por favor, digite uma mensagem válida (1-500 caracteres, apenas letras, números e pontuação básica).', 'error')
            return render_template('alerts/message.html')
        
        valid_types = ['general', 'suggestion', 'complaint', 'compliment', 'question']
        if message_type not in valid_types:
            message_type = 'general'
        
        passenger_session_id = session['passenger_session_id']
        if not check_alert_rate_limit(passenger_session_id, AlertType.MESSAGE, minutes=5, max_alerts=5):
            current_app.logger.warning(f'Rate limit exceeded for messages by passenger {passenger_session_id}')
            flash('Você está enviando muitas mensagens. Aguarde alguns minutos.', 'error')
            return render_template('alerts/message.html')
        
        try:
            alert = Alert.create_message(
                trip_id=session['trip_id'],
                passenger_session_id=passenger_session_id,
                message_text=message_text,
                message_type=message_type
            )
        except Exception as e:
            current_app.logger.error(f'Error creating message: {e}')
            flash('Erro interno. Tente novamente.', 'error')
            return render_template('alerts/message.html')
        
        if alert:
            try:
                passenger_session = PassengerSession.query.get(passenger_session_id)
                if passenger_session:
                    passenger_session.update_activity()
            except Exception as e:
                current_app.logger.error(f'Error updating passenger activity: {e}')
            
            current_app.logger.info(f'Message sent by passenger {passenger_session_id}: {message_type} - {message_text[:50]}')
            flash('Mensagem enviada ao motorista!', 'success')
            return redirect(url_for('main.menu'))
        else:
            flash('Erro ao enviar mensagem. Tente novamente.', 'error')
    
    return render_template('alerts/message.html')

@alerts_bp.route('/api/alerts', methods=['GET'])
@login_required
@limiter.limit("30 per minute")
def api_get_alerts():
    try:
        passenger_session_id = session.get('passenger_session_id')
        
        alerts = Alert.query.filter_by(
            passenger_session_id=passenger_session_id
        ).order_by(Alert.created_at.desc()).limit(10).all()
        
        return jsonify([alert.get_display_info() for alert in alerts])
    except Exception as e:
        current_app.logger.error(f'Error fetching alerts API: {e}')
        return jsonify({'error': 'Internal server error'}), 500

@alerts_bp.route('/api/alerts/<int:alert_id>/status', methods=['GET'])
@login_required
@limiter.limit("60 per minute")
def api_get_alert_status(alert_id):
    try:
        passenger_session_id = session.get('passenger_session_id')
        
        if not isinstance(alert_id, int) or alert_id <= 0:
            return jsonify({'error': 'Invalid alert ID'}), 400
        
        alert = Alert.query.filter_by(
            id=alert_id,
            passenger_session_id=passenger_session_id
        ).first()
        
        if not alert:
            return jsonify({'error': 'Alert not found'}), 404
        
        return jsonify(alert.get_display_info())
    except Exception as e:
        current_app.logger.error(f'Error fetching alert status API: {e}')
        return jsonify({'error': 'Internal server error'}), 500