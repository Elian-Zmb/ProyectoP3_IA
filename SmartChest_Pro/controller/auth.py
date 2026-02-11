from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required
from werkzeug.security import check_password_hash
from controller.database import get_db_connection
from controller.UserMixin import Usuario


auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id_usuario, username, password_hash, nombre_completo, id_rol FROM Usuarios WHERE username = ?", (username,))
        user_data = cursor.fetchone()
        conn.close()

        if user_data and check_password_hash(user_data[2], password):
            user_obj = Usuario(user_data[0], user_data[1], user_data[3], user_data[4])
            login_user(user_obj)
            
            return redirect(url_for('dashboard'))
        
        flash("Credenciales inválidas.")
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    session.clear() # Limpia también los datos temporales de la imagen
    return redirect(url_for('auth.login'))