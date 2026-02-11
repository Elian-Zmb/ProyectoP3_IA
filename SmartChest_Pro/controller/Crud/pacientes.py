from flask import Blueprint, render_template, request, redirect, url_for, flash
from controller.database import get_db_connection
from werkzeug.security import generate_password_hash
from controller.restrict_Routes import especialista_required
from flask_login import login_required



pacientes_bp = Blueprint('pacientes', __name__)

@pacientes_bp.route('/gestion-pacientes')
@login_required
@especialista_required
def gestionar():
    conn = get_db_connection()
    cursor = conn.cursor()
    # Query para la lista de pacientes registrados
    cursor.execute("SELECT * FROM Pacientes ORDER BY fecha_registro DESC")
    pacientes = cursor.fetchall()
    conn.close()
    # RETORNA EL ARCHIVO DE GESTIÓN DE PACIENTES
    return render_template('gestion_pacientes.html', pacientes=pacientes)

@pacientes_bp.route('/paciente/nuevo')
@login_required
@especialista_required
def crear():
    # Solo renderiza el formulario
    return render_template('form_paciente.html', paciente=None)

@pacientes_bp.route('/paciente/editar/<id_paciente>')
@login_required
@especialista_required
def editar(id_paciente):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Pacientes WHERE id_paciente = ?", (id_paciente,))
    paciente = cursor.fetchone()
    conn.close()
    # Reutilizamos el mismo template
    return render_template('form_paciente.html', paciente=paciente)

# 2. Ruta para procesar el guardado (POST)
@pacientes_bp.route('/paciente/guardar', methods=['POST'])
@login_required
@especialista_required
def guardar():
    # 1. Capturar datos del formulario
    id_p = request.form.get('id_paciente')
    nombre_f = request.form.get('nombre')
    apellido_f = request.form.get('apellido')
    f_nac = request.form.get('fecha_nacimiento')
    # Manejar fecha vacía para evitar errores de conversión en SQL
    if not f_nac: f_nac = None 
    
    gen = request.form.get('genero')
    tel = request.form.get('telefono')
    mail = request.form.get('email')
    direc = request.form.get('direccion')

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # VERIFICAR SI EL PACIENTE YA EXISTE
        cursor.execute("SELECT id_usuario FROM Pacientes WHERE id_paciente = ?", (id_p,))
        existe = cursor.fetchone()

        if existe:
            # --- MODO EDICIÓN ---
            cursor.execute("""
                UPDATE Pacientes 
                SET nombre=?, apellido=?, fecha_nacimiento=?, genero=?, telefono=?, email=?, direccion=?
                WHERE id_paciente=?
            """, (nombre_f, apellido_f, f_nac, gen, tel, mail, direc, id_p))
            
            conn.commit()
            flash("Expediente actualizado correctamente.", "success")
        
        else:
            # --- MODO NUEVO REGISTRO ---
            # Generación automática de credenciales
            primer_nombre = nombre_f.split()[0].lower()
            nuevo_username = f"{primer_nombre}.{id_p[-3:]}" 
            password_plano = f"{primer_nombre}123"
            
            # ¡IMPORTANTE! Usar 'password_hash' para coincidir con tu tabla Usuarios
            p_hash = generate_password_hash(password_plano)
            
            # Nombre completo para la tabla Usuarios
            full_name = f"{nombre_f} {apellido_f}"

            # 1. Crear Usuario (Usando password_hash y nombre_completo)
            cursor.execute("""
                INSERT INTO Usuarios (username, password_hash, nombre_completo, email, id_rol) 
                OUTPUT INSERTED.id_usuario 
                VALUES (?, ?, ?, ?, 2)
            """, (nuevo_username, p_hash, full_name, mail))
            
            id_u_generado = cursor.fetchone()[0]

            # 2. Crear Paciente
            cursor.execute("""
                INSERT INTO Pacientes (id_paciente, id_usuario, nombre, apellido, 
                                     fecha_nacimiento, genero, telefono, email, direccion)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (id_p, id_u_generado, nombre_f, apellido_f, f_nac, gen, tel, mail, direc))

            conn.commit()
            flash(f"Registro exitoso. Usuario: {nuevo_username} | Clave: {password_plano}", "success")

    except Exception as e:
        conn.rollback()
        print(f"DEBUG ERROR: {e}") 
        flash(f"Error técnico: {str(e)}", "error")
    finally:
        conn.close()

    return redirect(url_for('pacientes.gestionar'))