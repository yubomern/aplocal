import os
import redis
import json
import jwt
from functools import wraps
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_cors import CORS
import uuid

from database import db, User, Equipment, Gallery, Tracability
from forms import (LoginForm, RegisterForm, EquipmentForm, GalleryForm, 
                   TaskForm, DeleteTaskForm, UpdateTaskForm)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///equipment.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['JWT_SECRET_KEY'] = 'jwt-secret-key-change-in-production'
app.config['JWT_EXPIRATION_HOURS'] = 24

# Enable CORS
CORS(app, resources={r"/api/*": {"origins": "http://localhost:3000"}})

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Redis connection
try:
    r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
    r.ping()
    REDIS_AVAILABLE = True
except redis.ConnectionError:
    REDIS_AVAILABLE = False
    print("Warning: Redis is not available. Task features will be disabled.")

# Ensure upload directories exist
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'images'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs'), exist_ok=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# JWT Token decorator
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        if 'Authorization' in request.headers:
            token = request.headers['Authorization'].split(" ")[1]
        
        if not token:
            return jsonify({'message': 'Token is missing!'}), 401
        
        try:
            data = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=["HS256"])
            current_user = User.query.filter_by(id=data['user_id']).first()
        except:
            return jsonify({'message': 'Token is invalid!'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

# Decorators
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.username != 'admin':
            flash('You need admin privileges to access this page.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

# ==================== API ROUTES ====================

# Authentication API
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No input data provided'}), 400
    
    # Check if user exists
    if User.query.filter_by(username=data.get('username')).first():
        return jsonify({'message': 'Username already exists'}), 400
    
    if User.query.filter_by(email=data.get('email')).first():
        return jsonify({'message': 'Email already registered'}), 400
    
    # Create new user
    hashed_password = generate_password_hash(data.get('password'), method='pbkdf2:sha256')
    user = User(
        username=data.get('username'),
        email=data.get('email'),
        password=hashed_password
    )
    
    try:
        db.session.add(user)
        db.session.commit()
        
        # Generate token
        token = jwt.encode({
            'user_id': user.id,
            'username': user.username,
            'exp': datetime.utcnow() + timedelta(hours=app.config['JWT_EXPIRATION_HOURS'])
        }, app.config['JWT_SECRET_KEY'])
        
        return jsonify({
            'message': 'User created successfully',
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email
            }
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error creating user'}), 500

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    
    if not data:
        return jsonify({'message': 'No input data provided'}), 400
    
    user = User.query.filter_by(username=data.get('username')).first()
    
    if not user or not check_password_hash(user.password, data.get('password')):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    # Generate token
    token = jwt.encode({
        'user_id': user.id,
        'username': user.username,
        'exp': datetime.utcnow() + timedelta(hours=app.config['JWT_EXPIRATION_HOURS'])
    }, app.config['JWT_SECRET_KEY'])
    
    return jsonify({
        'message': 'Login successful',
        'token': token,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email
        }
    }), 200

@app.route('/api/profile', methods=['GET'])
@token_required
def api_profile(current_user):
    return jsonify({
        'id': current_user.id,
        'username': current_user.username,
        'email': current_user.email,
        'created_at': current_user.created_at.isoformat()
    }), 200

# Equipment API
@app.route('/api/equipment', methods=['GET'])
def api_get_equipment():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    equipment_query = Equipment.query.order_by(Equipment.created_at.desc())
    pagination = equipment_query.paginate(page=page, per_page=per_page, error_out=False)
    
    equipment_list = [{
        'id': e.id,
        'name': e.name,
        'description': e.description,
        'image': e.image,
        'pdf_file': e.pdf_file,
        'created_at': e.created_at.isoformat(),
        'user_id': e.user_id,
        'gallery_count': len(e.galleries),
        'tracability_count': len(e.tracabilities)
    } for e in pagination.items]
    
    return jsonify({
        'equipment': equipment_list,
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
        'per_page': per_page
    }), 200

@app.route('/api/equipment/<int:id>', methods=['GET'])
def api_get_equipment_detail(id):
    equipment = Equipment.query.get_or_404(id)
    
    # Get gallery images
    gallery = [{
        'id': g.id,
        'image': g.image,
        'created_at': g.created_at.isoformat()
    } for g in equipment.galleries]
    
    # Get tracability
    tracability = [{
        'id': t.id,
        'action': t.action,
        'details': t.details,
        'created_at': t.created_at.isoformat(),
        'user_id': t.user_id
    } for t in equipment.tracabilities]
    
    return jsonify({
        'id': equipment.id,
        'name': equipment.name,
        'description': equipment.description,
        'image': equipment.image,
        'pdf_file': equipment.pdf_file,
        'created_at': equipment.created_at.isoformat(),
        'user_id': equipment.user_id,
        'gallery': gallery,
        'tracability': tracability
    }), 200

@app.route('/api/equipment', methods=['POST'])
@token_required
def api_create_equipment(current_user):
    # Handle multipart form data
    name = request.form.get('name')
    description = request.form.get('description')
    
    if not name:
        return jsonify({'message': 'Name is required'}), 400
    
    equipment = Equipment(
        name=name,
        description=description,
        user_id=current_user.id
    )
    
    # Handle main image upload
    if 'image' in request.files:
        image = request.files['image']
        if image and image.filename:
            filename = secure_filename(image.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'images', unique_filename)
            image.save(filepath)
            equipment.image = f"uploads/images/{unique_filename}"
    
    # Handle PDF upload
    if 'pdf_file' in request.files:
        pdf = request.files['pdf_file']
        if pdf and pdf.filename:
            filename = secure_filename(pdf.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs', unique_filename)
            pdf.save(filepath)
            equipment.pdf_file = f"uploads/pdfs/{unique_filename}"
    
    try:
        db.session.add(equipment)
        db.session.commit()
        
        # Add tracability
        tracability = Tracability(
            equipement_id=equipment.id,
            action='CREATE',
            details=f'Equipment "{equipment.name}" created',
            user_id=current_user.id
        )
        db.session.add(tracability)
        db.session.commit()
        
        return jsonify({
            'message': 'Equipment created successfully',
            'id': equipment.id,
            'name': equipment.name
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error creating equipment'}), 500

@app.route('/api/equipment/<int:id>', methods=['PUT'])
@token_required
def api_update_equipment(current_user, id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check permission
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        return jsonify({'message': 'Permission denied'}), 403
    
    # Handle form data
    name = request.form.get('name')
    description = request.form.get('description')
    
    if name:
        equipment.name = name
    if description:
        equipment.description = description
    
    # Handle main image upload
    if 'image' in request.files:
        image = request.files['image']
        if image and image.filename:
            # Delete old image
            if equipment.image:
                old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.image.replace('uploads/', ''))
                if os.path.exists(old_image_path):
                    os.remove(old_image_path)
            
            filename = secure_filename(image.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'images', unique_filename)
            image.save(filepath)
            equipment.image = f"uploads/images/{unique_filename}"
    
    # Handle PDF upload
    if 'pdf_file' in request.files:
        pdf = request.files['pdf_file']
        if pdf and pdf.filename:
            # Delete old PDF
            if equipment.pdf_file:
                old_pdf_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.pdf_file.replace('uploads/', ''))
                if os.path.exists(old_pdf_path):
                    os.remove(old_pdf_path)
            
            filename = secure_filename(pdf.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs', unique_filename)
            pdf.save(filepath)
            equipment.pdf_file = f"uploads/pdfs/{unique_filename}"
    
    try:
        db.session.commit()
        
        # Add tracability
        tracability = Tracability(
            equipement_id=equipment.id,
            action='UPDATE',
            details=f'Equipment updated',
            user_id=current_user.id
        )
        db.session.add(tracability)
        db.session.commit()
        
        return jsonify({'message': 'Equipment updated successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error updating equipment'}), 500

@app.route('/api/equipment/<int:id>', methods=['DELETE'])
@token_required
def api_delete_equipment(current_user, id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check permission
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        return jsonify({'message': 'Permission denied'}), 403
    
    # Delete associated files
    if equipment.image:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.image.replace('uploads/', ''))
        if os.path.exists(image_path):
            os.remove(image_path)
    
    if equipment.pdf_file:
        pdf_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.pdf_file.replace('uploads/', ''))
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
    
    # Delete gallery images
    for gallery in equipment.galleries:
        if gallery.image:
            gallery_path = os.path.join(app.config['UPLOAD_FOLDER'], gallery.image.replace('uploads/', ''))
            if os.path.exists(gallery_path):
                os.remove(gallery_path)
    
    try:
        db.session.delete(equipment)
        db.session.commit()
        return jsonify({'message': 'Equipment deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error deleting equipment'}), 500

# Gallery API
@app.route('/api/equipment/<int:id>/gallery', methods=['POST'])
@token_required
def api_upload_gallery(current_user, id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check permission
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        return jsonify({'message': 'Permission denied'}), 403
    
    if 'images' not in request.files:
        return jsonify({'message': 'No images provided'}), 400
    
    images = request.files.getlist('images')
    uploaded = []
    
    for image in images:
        if image and image.filename:
            filename = secure_filename(image.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'images', unique_filename)
            image.save(filepath)
            
            gallery = Gallery(
                equipement_id=equipment.id,
                image=f"uploads/images/{unique_filename}"
            )
            db.session.add(gallery)
            uploaded.append(gallery)
    
    try:
        db.session.commit()
        return jsonify({
            'message': f'{len(uploaded)} images uploaded successfully',
            'count': len(uploaded)
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error uploading images'}), 500

@app.route('/api/gallery/<int:id>', methods=['DELETE'])
@token_required
def api_delete_gallery_image(current_user, id):
    gallery = Gallery.query.get_or_404(id)
    equipment = Equipment.query.get(gallery.equipement_id)
    
    # Check permission
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        return jsonify({'message': 'Permission denied'}), 403
    
    # Delete file
    if gallery.image:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], gallery.image.replace('uploads/', ''))
        if os.path.exists(image_path):
            os.remove(image_path)
    
    try:
        db.session.delete(gallery)
        db.session.commit()
        return jsonify({'message': 'Image deleted successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'Error deleting image'}), 500

# Tasks API (Redis)
@app.route('/api/tasks', methods=['GET'])
def api_get_tasks():
    if not REDIS_AVAILABLE:
        return jsonify({'message': 'Redis not available'}), 503
    
    tasks = []
    for key in r.keys('task:*'):
        task = r.hgetall(key)
        tasks.append(task)
    
    # Sort by priority
    tasks.sort(key=lambda x: (-int(x.get('priority', 0)), x.get('created_at', '')), reverse=True)
    
    return jsonify(tasks), 200

@app.route('/api/tasks', methods=['POST'])
@token_required
def api_create_task(current_user):
    if not REDIS_AVAILABLE:
        return jsonify({'message': 'Redis not available'}), 503
    
    data = request.get_json()
    
    if not data or not data.get('title'):
        return jsonify({'message': 'Title is required'}), 400
    
    # Initialize counter if not exists
    if not r.exists('task_counter'):
        r.set('task_counter', 0)
    
    task_id = r.incr('task_counter')
    task_key = f"task:{task_id}"
    
    task_data = {
        'id': task_id,
        'title': data.get('title'),
        'description': data.get('description', ''),
        'priority': data.get('priority', 1),
        'created_at': datetime.now().isoformat(),
        'created_by': current_user.username
    }
    
    r.hmset(task_key, task_data)
    
    return jsonify({
        'message': 'Task created successfully',
        'task': task_data
    }), 201

@app.route('/api/tasks/<int:id>', methods=['PUT'])
@token_required
def api_update_task(current_user, id):
    if not REDIS_AVAILABLE:
        return jsonify({'message': 'Redis not available'}), 503
    
    task_key = f"task:{id}"
    
    if not r.exists(task_key):
        return jsonify({'message': 'Task not found'}), 404
    
    data = request.get_json()
    
    task_data = {
        'title': data.get('title'),
        'description': data.get('description', ''),
        'priority': data.get('priority', 1),
        'updated_at': datetime.now().isoformat()
    }
    
    r.hmset(task_key, task_data)
    
    return jsonify({'message': 'Task updated successfully'}), 200

@app.route('/api/tasks/<int:id>', methods=['DELETE'])
@token_required
def api_delete_task(current_user, id):
    if not REDIS_AVAILABLE:
        return jsonify({'message': 'Redis not available'}), 503
    
    task_key = f"task:{id}"
    
    if r.delete(task_key):
        return jsonify({'message': 'Task deleted successfully'}), 200
    else:
        return jsonify({'message': 'Task not found'}), 404

# Tracability API
@app.route('/api/tracability', methods=['GET'])
@token_required
def api_get_tracability(current_user):
    if current_user.username != 'admin':
        return jsonify({'message': 'Admin access required'}), 403
    
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    tracability_query = Tracability.query.order_by(Tracability.created_at.desc())
    pagination = tracability_query.paginate(page=page, per_page=per_page, error_out=False)
    
    tracability_list = [{
        'id': t.id,
        'equipement_id': t.equipement_id,
        'action': t.action,
        'details': t.details,
        'created_at': t.created_at.isoformat(),
        'user_id': t.user_id
    } for t in pagination.items]
    
    return jsonify({
        'tracability': tracability_list,
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
        'per_page': per_page
    }), 200

@app.route('/api/equipment/<int:id>/tracability', methods=['GET'])
@token_required
def api_equipment_tracability(current_user, id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check permission
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        return jsonify({'message': 'Permission denied'}), 403
    
    tracability_list = Tracability.query.filter_by(equipement_id=id).order_by(Tracability.created_at.desc()).all()
    
    return jsonify([{
        'id': t.id,
        'action': t.action,
        'details': t.details,
        'created_at': t.created_at.isoformat(),
        'user_id': t.user_id
    } for t in tracability_list]), 200

# ==================== WEB ROUTES ====================

# ... (keep all your existing web routes from previous implementation)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@example.com',
                password=generate_password_hash('admin123', method='pbkdf2:sha256')
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin user created (username: admin, password: admin123)")
    app.run(debug=True, port=5000)