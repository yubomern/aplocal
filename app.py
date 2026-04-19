import os
import redis
import json
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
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

# Decorators
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.username != 'admin':
            flash('You need admin privileges to access this page.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    equipment_list = Equipment.query.order_by(Equipment.created_at.desc()).limit(6).all()
    return render_template('index.html', equipment_list=equipment_list)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash('Logged in successfully!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already exists.', 'danger')
            return render_template('register.html', form=form)
        
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered.', 'danger')
            return render_template('register.html', form=form)
        
        hashed_password = generate_password_hash(form.password.data, method='pbkdf2:sha256')
        user = User(username=form.username.data, email=form.email.data, password=hashed_password)
        
        try:
            db.session.add(user)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred. Please try again.', 'danger')
    
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# Equipment CRUD
@app.route('/equipment')
def equipment_list():
    page = request.args.get('page', 1, type=int)
    equipment = Equipment.query.order_by(Equipment.created_at.desc()).paginate(page=page, per_page=9)
    return render_template('equipment.html', equipment=equipment)

@app.route('/equipment/add', methods=['GET', 'POST'])
@login_required
def add_equipment():
    form = EquipmentForm()
    
    if form.validate_on_submit():
        equipment = Equipment(
            name=form.name.data,
            description=form.description.data,
            user_id=current_user.id
        )
        
        # Handle main image upload
        if form.image.data:
            filename = secure_filename(form.image.data.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'images', unique_filename)
            form.image.data.save(filepath)
            equipment.image = f"uploads/images/{unique_filename}"
        
        # Handle PDF upload
        if form.pdf_file.data:
            filename = secure_filename(form.pdf_file.data.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs', unique_filename)
            form.pdf_file.data.save(filepath)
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
            
            flash('Equipment added successfully!', 'success')
            return redirect(url_for('equipment_list'))
        except Exception as e:
            db.session.rollback()
            flash('Error adding equipment.', 'danger')
    
    return render_template('add_equipment.html', form=form)

@app.route('/equipment/<int:id>')
def equipment_detail(id):
    equipment = Equipment.query.get_or_404(id)
    return render_template('equipment_detail.html', equipment=equipment)

@app.route('/equipment/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_equipment(id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check if user owns this equipment or is admin
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        flash('You do not have permission to edit this equipment.', 'danger')
        return redirect(url_for('equipment_list'))
    
    form = EquipmentForm()
    
    if form.validate_on_submit():
        old_name = equipment.name
        equipment.name = form.name.data
        equipment.description = form.description.data
        
        # Handle main image upload
        if form.image.data:
            # Delete old image if exists
            if equipment.image:
                old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.image.replace('uploads/', ''))
                if os.path.exists(old_image_path):
                    os.remove(old_image_path)
            
            filename = secure_filename(form.image.data.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'images', unique_filename)
            form.image.data.save(filepath)
            equipment.image = f"uploads/images/{unique_filename}"
        
        # Handle PDF upload
        if form.pdf_file.data:
            # Delete old PDF if exists
            if equipment.pdf_file:
                old_pdf_path = os.path.join(app.config['UPLOAD_FOLDER'], equipment.pdf_file.replace('uploads/', ''))
                if os.path.exists(old_pdf_path):
                    os.remove(old_pdf_path)
            
            filename = secure_filename(form.pdf_file.data.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'pdfs', unique_filename)
            form.pdf_file.data.save(filepath)
            equipment.pdf_file = f"uploads/pdfs/{unique_filename}"
        
        try:
            db.session.commit()
            
            # Add tracability
            tracability = Tracability(
                equipement_id=equipment.id,
                action='UPDATE',
                details=f'Equipment updated from "{old_name}" to "{equipment.name}"',
                user_id=current_user.id
            )
            db.session.add(tracability)
            db.session.commit()
            
            flash('Equipment updated successfully!', 'success')
            return redirect(url_for('equipment_detail', id=equipment.id))
        except Exception as e:
            db.session.rollback()
            flash('Error updating equipment.', 'danger')
    
    # Pre-populate form
    form.name.data = equipment.name
    form.description.data = equipment.description
    
    return render_template('edit_equipment.html', form=form, equipment=equipment)

@app.route('/equipment/delete/<int:id>', methods=['POST'])
@login_required
def delete_equipment(id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check if user owns this equipment or is admin
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        flash('You do not have permission to delete this equipment.', 'danger')
        return redirect(url_for('equipment_list'))
    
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
        flash('Equipment deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error deleting equipment.', 'danger')
    
    return redirect(url_for('equipment_list'))

# Gallery Management
@app.route('/equipment/<int:id>/gallery', methods=['GET', 'POST'])
@login_required
def manage_gallery(id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check if user owns this equipment or is admin
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        flash('You do not have permission to manage this gallery.', 'danger')
        return redirect(url_for('equipment_detail', id=id))
    
    form = GalleryForm()
    
    if form.validate_on_submit():
        images = request.files.getlist('images')
        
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
        
        try:
            db.session.commit()
            flash('Gallery images uploaded successfully!', 'success')
        except Exception as e:
            db.session.rollback()
            flash('Error uploading images.', 'danger')
        
        return redirect(url_for('manage_gallery', id=id))
    
    return render_template('gallery.html', equipment=equipment, form=form)

@app.route('/gallery/delete/<int:id>', methods=['POST'])
@login_required
def delete_gallery_image(id):
    gallery = Gallery.query.get_or_404(id)
    equipment_id = gallery.equipement_id
    
    # Check permission
    equipment = Equipment.query.get(equipment_id)
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        flash('You do not have permission to delete this image.', 'danger')
        return redirect(url_for('equipment_detail', id=equipment_id))
    
    # Delete file
    if gallery.image:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], gallery.image.replace('uploads/', ''))
        if os.path.exists(image_path):
            os.remove(image_path)
    
    try:
        db.session.delete(gallery)
        db.session.commit()
        flash('Image deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error deleting image.', 'danger')
    
    return redirect(url_for('manage_gallery', id=equipment_id))

# Tracability
@app.route('/tracability')
@login_required
@admin_required
def tracability():
    page = request.args.get('page', 1, type=int)
    tracability_list = Tracability.query.order_by(Tracability.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('tracability.html', tracability_list=tracability_list)

@app.route('/equipment/<int:id>/tracability')
@login_required
def equipment_tracability(id):
    equipment = Equipment.query.get_or_404(id)
    
    # Check if user owns this equipment or is admin
    if equipment.user_id != current_user.id and current_user.username != 'admin':
        flash('You do not have permission to view this tracability.', 'danger')
        return redirect(url_for('equipment_detail', id=id))
    
    tracability_list = Tracability.query.filter_by(equipement_id=id).order_by(Tracability.created_at.desc()).all()
    return render_template('equipment_tracability.html', equipment=equipment, tracability_list=tracability_list)

# Task Management with Redis
@app.route('/tasks', methods=['GET', 'POST'])
def tasks():
    if not REDIS_AVAILABLE:
        flash('Redis is not available. Task features are disabled.', 'warning')
        return render_template('tasks.html', redis_available=False)
    
    # Initialize Redis counter if not exists
    if not r.exists('task_counter'):
        r.set('task_counter', 0)
    
    # Create forms
    task_form = TaskForm(prefix='task')
    delete_form = DeleteTaskForm(prefix='delete')
    update_form = UpdateTaskForm(prefix='update')
    
    # Handle form submissions
    if task_form.validate_on_submit() and task_form.submit.data:
        task_id = r.incr('task_counter')
        task_key = f"task:{task_id}"
        
        task_data = {
            'id': task_id,
            'title': task_form.title.data,
            'description': task_form.shortdesc.data,
            'priority': task_form.priority.data,
            'created_at': datetime.now().isoformat(),
            'created_by': current_user.username if current_user.is_authenticated else 'anonymous'
        }
        
        r.hmset(task_key, task_data)
        flash('Task created successfully!', 'success')
        return redirect(url_for('tasks'))
    
    if delete_form.validate_on_submit() and delete_form.submit.data:
        if delete_form.key.data:
            r.delete(f"task:{delete_form.key.data}")
            flash('Task deleted successfully!', 'success')
        elif delete_form.title.data:
            # Delete by title (search all keys)
            for key in r.keys('task:*'):
                task = r.hgetall(key)
                if task.get('title') == delete_form.title.data:
                    r.delete(key)
                    flash('Task deleted successfully!', 'success')
                    break
        return redirect(url_for('tasks'))
    
    if update_form.validate_on_submit() and update_form.submit.data:
        task_key = f"task:{update_form.key.data}"
        if r.exists(task_key):
            task_data = {
                'title': update_form.title.data,
                'description': update_form.shortdesc.data,
                'priority': update_form.priority.data,
                'updated_at': datetime.now().isoformat()
            }
            r.hmset(task_key, task_data)
            flash('Task updated successfully!', 'success')
        else:
            flash('Task not found!', 'danger')
        return redirect(url_for('tasks'))
    
    # Get all tasks
    tasks_list = []
    for key in r.keys('task:*'):
        task = r.hgetall(key)
        tasks_list.append(task)
    
    # Sort by priority (higher first) and then by created_at
    tasks_list.sort(key=lambda x: (-int(x.get('priority', 0)), x.get('created_at', '')), reverse=True)
    
    return render_template('tasks.html', 
                         tasks=tasks_list, 
                         task_form=task_form, 
                         delete_form=delete_form, 
                         update_form=update_form,
                         redis_available=REDIS_AVAILABLE)

@app.route('/task/reset', methods=['POST'])
def reset_tasks():
    if not REDIS_AVAILABLE:
        flash('Redis is not available.', 'warning')
        return redirect(url_for('tasks'))
    
    # Delete all task keys
    for key in r.keys('task:*'):
        r.delete(key)
    r.delete('task_counter')
    flash('All tasks have been reset!', 'info')
    return redirect(url_for('tasks'))

# API Routes
@app.route('/api/equipment')
def api_equipment():
    equipment_list = Equipment.query.all()
    return jsonify([{
        'id': e.id,
        'name': e.name,
        'description': e.description,
        'image': e.image,
        'pdf_file': e.pdf_file,
        'created_at': e.created_at.isoformat()
    } for e in equipment_list])

@app.route('/api/tasks')
def api_tasks():
    if not REDIS_AVAILABLE:
        return jsonify({'error': 'Redis not available'}), 503
    
    tasks_list = []
    for key in r.keys('task:*'):
        tasks_list.append(r.hgetall(key))
    return jsonify(tasks_list)

# Initialize database
@app.cli.command("init-db")
def init_db():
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
    print("Database initialized!")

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
    app.run(debug=True)