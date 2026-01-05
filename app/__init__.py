from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
from dotenv import load_dotenv
import os
import logging
from logging.handlers import RotatingFileHandler

db = SQLAlchemy()
limiter = Limiter(key_func=get_remote_address)

def create_app(config_name=None):
    load_dotenv()
    
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    app = Flask(__name__)
    
    configure_app(app, config_name)
    initialize_extensions(app)
    configure_logging(app)
    configure_security(app)
    register_blueprints(app)
    register_error_handlers(app)
    
    with app.app_context():
        db.create_all()
    
    return app

def configure_app(app, config_name):
    from config import config
    
    config_class = config.get(config_name, config['default'])
    app.config.from_object(config_class)
    
    app.config['CONFIG_NAME'] = config_name

def initialize_extensions(app):
    db.init_app(app)
    limiter.init_app(app)

def configure_logging(app):
    if not app.debug and not app.testing:
        if not os.path.exists('logs'):
            os.mkdir('logs')
        
        file_handler = RotatingFileHandler(
            f'logs/{app.config.get("LOG_FILE", "app.log")}',
            maxBytes=10240000,
            backupCount=10
        )
        
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        
        file_handler.setLevel(getattr(logging, app.config.get('LOG_LEVEL', 'INFO')))
        app.logger.addHandler(file_handler)
        
        app.logger.setLevel(getattr(logging, app.config.get('LOG_LEVEL', 'INFO')))
        app.logger.info('ILHA FROTA startup')

def configure_security(app):
    if not app.debug:
        csp = {
            'default-src': "'self'",
            'script-src': "'self' 'unsafe-inline'",
            'style-src': "'self' 'unsafe-inline'",
            'img-src': "'self' data:",
            'font-src': "'self'",
            'connect-src': "'self'"
        }
        
        Talisman(
            app,
            force_https=app.config.get('SESSION_COOKIE_SECURE', False),
            content_security_policy=csp,
            content_security_policy_nonce_in=['script-src', 'style-src']
        )

def register_blueprints(app):
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.alerts import alerts_bp
    
    from app.models.global_passenger import GlobalPassengerNumber
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(main_bp, url_prefix='/')
    app.register_blueprint(alerts_bp, url_prefix='/alerts')

def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found_error(error):
        from flask import render_template
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template
        db.session.rollback()
        app.logger.error(f'Server Error: {error}')
        return render_template('errors/500.html'), 500
    
    @app.errorhandler(403)
    def forbidden_error(error):
        from flask import render_template
        return render_template('errors/403.html'), 403
    
    @app.errorhandler(429)
    def ratelimit_handler(e):
        from flask import render_template, jsonify, request
        if request.is_json:
            return jsonify({'error': 'Rate limit exceeded', 'message': str(e.description)}), 429
        return render_template('errors/429.html'), 429