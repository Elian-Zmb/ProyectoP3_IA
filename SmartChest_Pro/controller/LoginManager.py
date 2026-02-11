from flask_login import LoginManager
from controller.database import get_db_connection
from controller.UserMixin import Usuario

login_manager = LoginManager()
login_manager.login_view = 'login' # Redirige aquí si intentan entrar a ruta protegida
login_manager.login_message = "Por favor inicia sesión para acceder."

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    # Convertimos user_id a int para asegurar compatibilidad con la DB
    cursor.execute("SELECT id_usuario, username, nombre_completo, id_rol FROM Usuarios WHERE id_usuario = ?", (int(user_id),))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return Usuario(row[0], row[1], row[2], row[3])
    return None