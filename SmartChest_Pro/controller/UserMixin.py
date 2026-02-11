from flask_login import UserMixin

class Usuario(UserMixin):
    def __init__(self, id_usuario, username, nombre_completo, id_rol):
        self.id = id_usuario         # Requerido por Flask-Login
        self.id_usuario = id_usuario # Requerido por tu lógica de SQL
        self.username = username
        self.nombre_completo = nombre_completo
        self.id_rol = id_rol

    @property
    def es_especialista(self):
        return int(self.id_rol) == 1

    @property
    def es_paciente(self):
        return int(self.id_rol) == 2