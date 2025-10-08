from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import numpy as np
from PIL import Image
import tensorflow as tf
from functools import wraps
import uuid
import base64
import serial

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'plantscan_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///plantscan.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg'}

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize database
db = SQLAlchemy(app)

# Load the trained model
model = tf.keras.models.load_model('plant_scan.h5')

# Class names from your training data
class_names = [
    "Potato___Early_blight", 
    "Potato___Late_blight", 
    "Potato___healthy",
    "Tomato___Bacterial_spot", 
    "Tomato___Early_blight", 
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold", 
    "Tomato___Septoria_leaf_spot", 
    "Tomato___Spider_mites_Two-spotted_spider_mite",
    "Tomato___Target_Spot", 
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus", 
    "Tomato___healthy"
]

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')
    detections = db.relationship('Detection', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'

class Detection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    image_path = db.Column(db.String(200), nullable=False)
    predicted_class = db.Column(db.String(100), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Detection {self.id}>'

# Create database tables
with app.app_context():
    db.create_all()
    # Create admin user if not exists
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            password=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin)
        db.session.commit()

# Helper functions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page', 'danger')
            return redirect(url_for('login'))
        
        user = User.query.get(session['user_id'])
        if user.role != 'admin':
            flash('Admin access required', 'danger')
            return redirect(url_for('dashboard'))
        
        return f(*args, **kwargs)
    return decorated_function

def preprocess_image(img_path):
    image = Image.open(img_path)  
    image_array = np.array(image)
    img_batch = np.expand_dims(image_array, axis=0)
    return img_batch

def predict(img_path):
    processed_image = preprocess_image(img_path)
    predictions = model.predict(processed_image)


    predicted_class = class_names[np.argmax(predictions[0])]
    confidence = round(100 * np.max(predictions[0]),2)
    print(f"Predicted Class: {predicted_class}, Confidence: {confidence}%")  # Debugging
    return predicted_class, confidence

# Routes
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not username or not password:
            flash('Username and password are required', 'danger')
            return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'danger')
            return render_template('signup.html')
        
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username already exists', 'danger')
            return render_template('signup.html')
        
        # Create new user
        new_user = User(
            username=username,
            password=generate_password_hash(password)
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user = User.query.get(session['user_id'])
    return render_template('dashboard.html', user=user)

@app.route('/admin')
@admin_required
def admin_dashboard():
    users = User.query.filter_by(role='user').all()
    return render_template('admin_dashboard.html', users=users)

@app.route('/admin/user/<int:user_id>')
@admin_required
def user_history(user_id):
    user = User.query.get_or_404(user_id)
    detections = Detection.query.filter_by(user_id=user_id).order_by(Detection.timestamp.desc()).all()
    return render_template('user_history.html', user=user, detections=detections)

@app.route('/detect', methods=['GET', 'POST'])
@login_required
def detect():
    if request.method == 'POST':
        # Check if the request is from the webcam capture (AJAX request)
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'image_data' in request.form
        
        if 'file' in request.files:
            # Handle file upload
            file = request.files['file']
            if file.filename == '':
                flash('No file selected', 'danger')
                return redirect(request.url)
            
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                
                # Process the image and make prediction
                try:
                    predicted_class, confidence = predict(filepath)
                    
                    # Save detection to database
                    detection = Detection(
                        user_id=session['user_id'],
                        image_path=filename,
                        predicted_class=predicted_class,
                        confidence=confidence
                    )
                    db.session.add(detection)
                    db.session.commit()
                    
                    # Try serial communication
                    try_serial_communication(predicted_class)
                    
                    flash('Detection completed successfully!', 'success')
                    return render_template('result.html', 
                                          filename=filename, 
                                          predicted_class=predicted_class.replace('___', ' - '), 
                                          confidence=confidence,
                                          timestamp=detection.timestamp)
                except Exception as e:
                    flash(f'Error in detection: {str(e)}', 'danger')
                    return redirect(request.url)
        
        elif 'image_data' in request.form:
            # Handle base64 image data from webcam
            image_data = request.form['image_data']
            if ',' in image_data:
                image_data = image_data.split(',')[1]
            
            # Generate a unique filename
            filename = f"{uuid.uuid4()}.jpg"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            
            # Decode and save the image
            with open(filepath, "wb") as f:
                f.write(base64.b64decode(image_data))
            
            # Process the image and make prediction
            try:
                predicted_class, confidence = predict(filepath)
                
                # Save detection to database
                detection = Detection(
                    user_id=session['user_id'],
                    image_path=filename,
                    predicted_class=predicted_class,
                    confidence=confidence
                )
                db.session.add(detection)
                db.session.commit()
                
                # Try serial communication
                try_serial_communication(predicted_class)
                
                # Return JSON response for AJAX requests
                if is_ajax:
                    return jsonify({
                        'success': True,
                        'filename': filename,
                        'predicted_class': predicted_class.replace('___', ' - '),
                        'confidence': float(confidence),
                        'timestamp': detection.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                    })
                else:
                    flash('Detection completed successfully!', 'success')
                    return render_template('result.html', 
                                          filename=filename, 
                                          predicted_class=predicted_class.replace('___', ' - '), 
                                          confidence=confidence,
                                          timestamp=detection.timestamp)
            except Exception as e:
                error_msg = f'Error in detection: {str(e)}'
                if is_ajax:
                    return jsonify({'success': False, 'error': error_msg})
                else:
                    flash(error_msg, 'danger')
                    return redirect(request.url)
        else:
            if is_ajax:
                return jsonify({'success': False, 'error': 'No image data provided'})
            else:
                flash('No image file uploaded', 'danger')
                return redirect(request.url)
    
    return render_template('detect.html')

# Helper function for serial communication
# Helper function for serial communication
# Helper function for serial communication
# Helper function for serial communication
def try_serial_communication(predicted_class):
    """
    Attempts to communicate with Arduino/hardware device through serial port.
    Sends '1' if a disease is detected, '0' if plant is healthy.
    Includes robust error handling and port fallback mechanism.
    
    Args:
        predicted_class (str): The predicted plant disease class from the model
    """
    message = b'1' if 'healthy' not in predicted_class else b'0'
    
    status = "Disease detected" if message == '1' else "Healthy plant"
    
    print(f"Serial communication: {status} - Attempting to send {message}")
    
    # List of ports to try, starting with the default
    ports_to_try = ['COM8', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM9']
    
    for port in ports_to_try:
        try:
            print(f"Attempting serial connection on {port}...")
            ser = serial.Serial(port, 9600, timeout=1)
            
            # Wait a moment for connection to stabilize
            import time
            time.sleep(2)
            
            if ser.is_open:
                print(f"Connection established to {port}. Sending {message}...")
                ser.write(message)
                time.sleep(4)  # Wait for data to send
                ser.write(b'0')
                time.sleep(4)  # Wait for data to send
                ser.close()
                print(f"Serial communication completed successfully on {port}")
                
                # If we found a working port that's different from our default, log it
                if port != 'COM8':
                    app.logger.info(f"NOTE: Serial connection successful on {port} instead of default COM8")
                    print(f"NOTE: Serial connection successful on {port} instead of default COM8")
                
                return True  # Exit after successful communication
                
        except serial.SerialException as e:
            error_message = f'Serial communication error on {port}: {str(e)}'
            print(error_message)
            app.logger.warning(error_message)
            # Continue to next port
            pass  # Explicit pass for failed connection
    
    # If we reach this point, all ports failed
    print("Failed to establish serial connection on any available port")
    app.logger.error("Failed to establish serial connection on any available port")
    return False
@app.route('/history')
@login_required
def history():
    user_id = session['user_id']
    detections = Detection.query.filter_by(user_id=user_id).order_by(Detection.timestamp.desc()).all()
    return render_template('history.html', detections=detections)

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=True)