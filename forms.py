from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, IntegerField, PasswordField, SubmitField, SelectField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
import re

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')
    
    def validate_username(self, username):
        if not re.match("^[A-Za-z0-9_-]*$", username.data):
            raise ValidationError('Username can only contain letters, numbers, underscores and hyphens.')

class EquipmentForm(FlaskForm):
    name = StringField('Equipment Name', validators=[DataRequired()])
    description = TextAreaField('Description')
    image = FileField('Main Image', validators=[FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')])
    pdf_file = FileField('PDF Document', validators=[FileAllowed(['pdf'], 'PDF only!')])
    submit = SubmitField('Save Equipment')

class GalleryForm(FlaskForm):
    images = FileField('Select Images', validators=[FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')])
    submit = SubmitField('Upload Images')

class TaskForm(FlaskForm):
    title = StringField('Task Title', validators=[DataRequired()])
    shortdesc = TextAreaField('Short Description')
    priority = IntegerField('Priority', default=1)
    submit = SubmitField('Create Task')

class DeleteTaskForm(FlaskForm):
    key = StringField('Task Key')
    title = StringField('Task Title')
    submit = SubmitField('Delete')

class UpdateTaskForm(FlaskForm):
    key = StringField('Task Key', validators=[DataRequired()])
    title = StringField('Task Title', validators=[DataRequired()])
    shortdesc = TextAreaField('Short Description')
    priority = IntegerField('Priority', default=1)
    submit = SubmitField('Update')