
from datetime import datetime
import secrets
from flask import Flask, flash, render_template, request, redirect, url_for, session
import os
import cv2
import numpy as np
from controller.database import get_db_connection
from flask_login import login_required, current_user, login_user
from controller.restrict_Routes import especialista_required
from controller.UserMixin import Usuario
from controller.LoginManager import login_manager
from werkzeug.utils import secure_filename
from controller.ai_controller import preprocess_image, generate_gradcam, model
from controller.auth import auth_bp
from controller.Crud.pacientes import pacientes_bp


app = Flask(__name__)
app.secret_key = 'smartchest_secret_key' # Necesario para usar session

app.register_blueprint(auth_bp)
app.register_blueprint(pacientes_bp)

login_manager.init_app(app)

# Obtener la ruta absoluta del directorio donde está app.py
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Configurar UPLOAD_FOLDER como ruta absoluta
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Crear la carpeta con permisos si no existe
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@app.route('/')
def index():
    # Redirige automáticamente al login al abrir la página
    return redirect(url_for('auth.login'))



@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    stats = {
        'total': 0,
        'normal': 0,
        'positivos': 0, # Cambiamos 'neumonia' por 'positivos' general
        'recientes': []
    }
    
    if conn:
        cursor = conn.cursor()
        
        # LÓGICA DE FILTRADO: Si es paciente, solo ve lo suyo. Si es médico, ve todo.
        where_clause = ""
        params = []
        if not current_user.es_especialista:
            # Necesitamos el id_paciente vinculado al usuario actual
            cursor.execute("SELECT id_paciente FROM Pacientes WHERE id_usuario = ?", (current_user.id,))
            paciente = cursor.fetchone()
            id_p = paciente[0] if paciente else None
            where_clause = " WHERE id_paciente = ?"
            params = [id_p]

        # 1. Obtener conteos totales
        cursor.execute(f"SELECT COUNT(*) FROM Diagnosticos{where_clause}", params)
        stats['total'] = cursor.fetchone()[0]
        
        # 2. Conteo de Casos Normales (ID 1)
        sql_normal = f"SELECT COUNT(*) FROM Diagnosticos WHERE id_enfermedad = 1"
        if not current_user.es_especialista:
            sql_normal += " AND id_paciente = ?"
        cursor.execute(sql_normal, params)
        stats['normal'] = cursor.fetchone()[0]
        
        # 3. Conteo de Casos Positivos (Cualquier ID que NO sea 1: Neumonía, TB, Edema, etc.)
        sql_positivos = f"SELECT COUNT(*) FROM Diagnosticos WHERE id_enfermedad != 1"
        if not current_user.es_especialista:
            sql_positivos += " AND id_paciente = ?"
        cursor.execute(sql_positivos, params)
        stats['positivos'] = cursor.fetchone()[0]
        
        # 4. Obtener los 5 más recientes con JOIN para el nombre de la enfermedad
        query_recientes = f"""
            SELECT TOP 5 D.id_paciente, D.fecha_analisis, E.nombre_enfermedad, D.porcentaje_confianza 
            FROM Diagnosticos D
            JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
            {where_clause}
            ORDER BY D.fecha_analisis DESC
        """
        cursor.execute(query_recientes, params)
        stats['recientes'] = cursor.fetchall()
        
        conn.close()
    
    # Renderizado según rol
    if current_user.es_especialista:
        return render_template('dashboard_especialista.html', stats=stats)
    else:
        return render_template('portal_paciente.html', stats=stats)

@app.route('/nuevo-analisis')
@login_required
@especialista_required
def nuevo_analisis():
    conn = get_db_connection()
    cursor = conn.cursor()
    # Obtenemos ID, Nombre y Apellido para que el buscador tenga datos
    cursor.execute("SELECT id_paciente, nombre, apellido FROM Pacientes")
    pacientes = cursor.fetchall()
    conn.close()
    return render_template('upload.html', lista_pacientes=pacientes)


# NUEVA RUTA: Procesa la imagen subida
@app.route('/procesar-imagen', methods=['POST'])
@login_required
@especialista_required
def procesar_imagen():
    if 'file' not in request.files:
        flash("No se seleccionó ningún archivo.")
        return redirect(url_for('nuevo_analisis'))
    
    file = request.files['file']
    id_paciente = request.form.get('id_paciente')

    if file.filename == '' or not id_paciente:
        flash("Datos incompletos.")
        return redirect(url_for('nuevo_analisis'))

    # 1. Asegurar nombre de archivo limpio
    filename = secure_filename(file.filename)
    
    # 2. Generar la ruta ABSOLUTA para que Python guarde el archivo
    # Usamos app.config['UPLOAD_FOLDER'] que configuramos antes como absoluta
    filepath_fisico = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath_fisico)

    # 3. Guardar en sesión
    session['image_path'] = filepath_fisico  # Para uso interno de IA (OpenCV)
    session['archivo_nombre'] = filename      # Para uso de HTML (Generar URLs)
    session['paciente_analizado_id'] = id_paciente
    
    return redirect(url_for('ia_analysis'))

# NUEVA RUTA: Ejecuta la predicción real
# ... (Tus imports se mantienen igual) ...

@app.route('/ejecutar-prediccion')
@login_required
@especialista_required
def ejecutar_prediccion():
    filepath = session.get('image_path')
    id_paciente_seleccionado = session.get('paciente_analizado_id') 
    nombre_archivo_orig = session.get('archivo_nombre')

    if not filepath or model is None:
        flash("Error: Imagen o modelo no disponible.")
        return redirect(url_for('nuevo_analisis'))

    # --- 1. OBTENER DATOS CLÍNICOS DE LA BASE DE DATOS ---
    # Necesitamos los síntomas guardados previamente para alimentar la Rama B del modelo
    sintomas_vector = [0, 0, 0, 0, 30, 0] # Valores por defecto (F, T, D, R, E, Fu)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Buscamos los síntomas de la última solicitud pendiente/procesada de este paciente
        cursor.execute("""
            SELECT TOP 1 tiene_fiebre, tos_cronica, dolor_pecho, dificultad_respiratoria, edad_paciente, es_fumador 
            FROM Sintomas_Pacientes sp
            JOIN Solicitudes s ON sp.id_solicitud = s.id_solicitud
            WHERE s.id_paciente = ?
            ORDER BY s.fecha_solicitud DESC
        """, (id_paciente_seleccionado,))
        row_sintomas = cursor.fetchone()
        
        if row_sintomas:
            # Normalizamos la edad a escala 0-1 (vital para la red neuronal)
            sintomas_vector = [
                float(row_sintomas[0]), # Fiebre
                float(row_sintomas[1]), # Tos
                float(row_sintomas[2]), # Dolor
                float(row_sintomas[3]), # Respiración
                float(row_sintomas[4]) / 100.0, # Edad normalizada
                float(row_sintomas[5])  # Fumador
            ]
        conn.close()
    except Exception as e:
        print(f"Error recuperando síntomas: {e}")

    # --- 2. IA: PROCESAMIENTO MULTIMODAL ---
    # Preparamos la imagen (Rama A) y el vector clínico (Rama B)
    processed_img = preprocess_image(filepath) # Debe retornar (1, 224, 224, 3)
    clinico_array = np.array([sintomas_vector], dtype='float32') # (1, 6)

    # Diccionario con nombres exactos de las capas de entrada del modelo
    input_dict = {
        "entrada_imagen": processed_img,
        "entrada_clinica": clinico_array
    }
    
    # Realizar la predicción
    try:
        prediction = model.predict(input_dict)
    except Exception as e:
        print(f"Error en predicción: {e}")
        # Intento de respaldo si los nombres de capa fallan
        prediction = model.predict([processed_img, clinico_array])
    
    categorias = {
        0: {"nombre": "Atelectasia", "id": 4},
        1: {"nombre": "Derrame Pleural", "id": 3},
        2: {"nombre": "Edema Pulmonar", "id": 5},
        3: {"nombre": "Neumonía", "id": 2},
        4: {"nombre": "Normal / Sano", "id": 1},
        5: {"nombre": "Tuberculosis", "id": 6}
    }
    
    idx_prediccion = np.argmax(prediction[0])
    confianza = round(float(prediction[0][idx_prediccion]) * 100, 2)
    
    # --- 3. LÓGICA DE ALERTAS ---
    if confianza >= 70:
        resultado_texto = categorias[idx_prediccion]["nombre"]
        id_enfermedad = categorias[idx_prediccion]["id"]
        interpretacion = f"Análisis concluyente: {resultado_texto}. El modelo multimodal cruzó la imagen con el perfil clínico del paciente."
        nivel_alerta = "success"
    elif 40 <= confianza < 70:
        resultado_texto = categorias[idx_prediccion]["nombre"]
        id_enfermedad = categorias[idx_prediccion]["id"]
        interpretacion = f"Sospecha de {resultado_texto}. Confianza moderada. Se sugiere revisión urgente de la sintomatología."
        nivel_alerta = "warning"
    else:
        resultado_texto = "No Concluyente"
        id_enfermedad = 1
        interpretacion = "Baja confianza. La imagen y los síntomas no presentan una correlación clara para las patologías conocidas."
        nivel_alerta = "danger"

    # --- 4. GRAD-CAM (Explicabilidad) ---
    ruta_heatmap = None
    try:
        # En DenseNet121 'relu' suele ser la última capa antes del pooling
        heatmap = generate_gradcam(processed_img, clinico_array, model, "relu")
        
        img_orig = cv2.imread(filepath)
        heatmap = cv2.resize(heatmap, (img_orig.shape[1], img_orig.shape[0]))
        heatmap = np.uint8(255 * heatmap)
        heatmap = cv2.applyColorMap(heatmap, cv2.COLORMAP_JET)
        
        superimposed_img = cv2.addWeighted(img_orig, 0.6, heatmap, 0.4, 0)
        
        heatmap_filename = f"heatmap_{nombre_archivo_orig}"
        heatmap_path_fisico = os.path.join(app.config['UPLOAD_FOLDER'], heatmap_filename)
        cv2.imwrite(heatmap_path_fisico, superimposed_img)
        ruta_heatmap = heatmap_filename
        
    except Exception as e:
        print(f"Advertencia Grad-CAM: {e}")

    # --- 5. GUARDAR RESULTADOS ---
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO Diagnosticos 
            (id_paciente, id_enfermedad, porcentaje_confianza, ruta_imagen_procesada, fecha_analisis)
            VALUES (?, ?, ?, ?, GETDATE())
        """, (id_paciente_seleccionado, id_enfermedad, confianza, nombre_archivo_orig))
        conn.commit()
        conn.close()

        session['resultado_ia'] = {
            'id_paciente': id_paciente_seleccionado,
            'diagnostico': resultado_texto,
            'confianza': confianza,
            'interpretacion': interpretacion,
            'nivel_alerta': nivel_alerta,
            'ruta': nombre_archivo_orig,
            'ruta_heatmap': ruta_heatmap 
        }
        return redirect(url_for('resultados'))
    except Exception as e:
        print(f"Error SQL Final: {e}")
        return redirect(url_for('dashboard'))


@app.route('/resultados')
def resultados():
    res = session.get('resultado_ia', {})
    return render_template('resultados.html', res=res)

@app.route('/ia-analysis')
def ia_analysis():
    return render_template('ia_analysis.html')

@app.route("/historial")
@login_required
def historial():
    conn = get_db_connection()
    lista_historial = []
    
    if conn:
        cursor = conn.cursor()
        
        # Mejoramos la consulta para traer el ID de enfermedad y poder asignar colores/iconos
        if current_user.es_especialista:
            query = """
                SELECT D.id_paciente, D.fecha_analisis, E.nombre_enfermedad, 
                       D.porcentaje_confianza, D.ruta_imagen_procesada, U.nombre_completo,
                       E.id_enfermedad
                FROM Diagnosticos D
                JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
                JOIN Pacientes P ON D.id_paciente = P.id_paciente
                JOIN Usuarios U ON P.id_usuario = U.id_usuario
                ORDER BY D.fecha_analisis DESC
            """
            cursor.execute(query)
        else:
            query = """
                SELECT D.id_paciente, D.fecha_analisis, E.nombre_enfermedad, 
                       D.porcentaje_confianza, D.ruta_imagen_procesada, U.nombre_completo,
                       E.id_enfermedad
                FROM Diagnosticos D
                JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
                JOIN Pacientes P ON D.id_paciente = P.id_paciente
                JOIN Usuarios U ON P.id_usuario = U.id_usuario
                WHERE P.id_usuario = ?
                ORDER BY D.fecha_analisis DESC
            """
            cursor.execute(query, (current_user.id,))
        
        for row in cursor.fetchall():
            # Lógica de color de alerta basada en la confianza y el tipo de enfermedad
            # 1: Normal, el resto son patologías
            id_enf = row[6]
            conf = row[3]
            
            if id_enf == 1:
                alerta = "bg-emerald-100 text-emerald-700" # Seguro
            elif conf >= 70:
                alerta = "bg-rose-100 text-rose-700"    # Crítico
            else:
                alerta = "bg-amber-100 text-amber-700"  # Revisión manual

            lista_historial.append({
                "id_paciente": row[0],
                "fecha": row[1],
                "resultado_ia": row[2],
                "porcentaje_confianza": conf,
                "ruta": row[4].replace('static/', '').replace('\\', '/') if row[4] else "",
                "nombre_paciente": row[5],
                "clase_alerta": alerta # Para usar en el HTML con Tailwind
            })
        conn.close()
        
    return render_template("historial.html", historial=lista_historial)

@app.route('/login-biometrico')
def login_biometrico():
    # 1. Captura de frame mediante OpenCV
    cap = cv2.VideoCapture(0)
    ret, frame = cap.read()
    cap.release()
    
    if not ret:
        flash("No se pudo acceder a la cámara.")
        return redirect(url_for('login'))

    # 2. Lógica de validación con la base de datos
    # Aquí se compararía el embedding del 'frame' con el guardado en SQL Server
    # Por ahora, simularemos un acceso exitoso para el Especialista
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id_usuario, username, nombre_completo, id_rol FROM Usuarios WHERE id_rol = 1")
    user_data = cursor.fetchone()
    conn.close()

    if user_data:
        user_obj = Usuario(user_data[0], user_data[1], user_data[2], user_data[3])
        login_user(user_obj)
        return redirect(url_for('dashboard'))
    
    flash("Rostro no reconocido.")
    return redirect(url_for('login'))

@app.route('/bandeja-solicitudes')
@login_required
@especialista_required
def bandeja_solicitudes():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Esta consulta une Solicitudes con Pacientes para obtener el nombre
    # y ordena por la fecha más reciente.
    cursor.execute("""
        SELECT 
            s.id_solicitud,
            p.nombre + ' ' + p.apellido AS paciente,
            s.fecha_solicitud,
            s.mensaje_paciente,
            s.estado,
            s.ruta_imagen_original
        FROM Solicitudes s
        JOIN Pacientes p ON s.id_paciente = p.id_paciente
        WHERE s.estado = 'Pendiente'
        ORDER BY s.fecha_solicitud DESC
    """)
    
    solicitudes = cursor.fetchall()
    conn.close()
    
    return render_template('bandeja.html', solicitudes=solicitudes)

@app.route('/reporte')
@app.route('/reporte/<id_paciente>')
@login_required
def reporte(id_paciente=None):
    res = None
    conn = get_db_connection()
    
    if not conn:
        return redirect(url_for('dashboard'))

    cursor = conn.cursor()

    # Caso A: Si venimos del Historial con un ID específico
    if id_paciente:
        # Consulta relacional con JOIN para obtener el nombre de la enfermedad
        query = """
            SELECT D.id_paciente, E.nombre_enfermedad, D.porcentaje_confianza, D.ruta_imagen_procesada, P.id_usuario
            FROM Diagnosticos D
            JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
            JOIN Pacientes P ON D.id_paciente = P.id_paciente
            WHERE D.id_paciente = ?
        """
        cursor.execute(query, (id_paciente,))
        row = cursor.fetchone()
        
        if row:
            # VALIDACIÓN DE SEGURIDAD: Si no es especialista y el reporte no es suyo, denegar acceso
            if not current_user.es_especialista and row[4] != int(current_user.id):
                conn.close()
                return "No tiene permiso para ver este reporte", 403
                
            res = {
                "id_paciente": row[0],
                "diagnostico": row[1],
                "confianza": row[2],
                "ruta": row[3].replace('static/', '').replace('\\', '/')
            }

    # Caso B: Si no hay ID o no se encontró, intentamos usar la sesión
    if not res:
        res = session.get('resultado_ia')

    # Caso C: Respaldo (Traer el último diagnóstico del usuario actual)
    if not res:
        if current_user.es_especialista:
            # El especialista ve el último global
            query_last = """
                SELECT TOP 1 D.id_paciente, E.nombre_enfermedad, D.porcentaje_confianza, D.ruta_imagen_procesada
                FROM Diagnosticos D
                JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
                ORDER BY D.fecha_analisis DESC
            """
            cursor.execute(query_last)
        else:
            # El paciente ve su último personal
            query_last = """
                SELECT TOP 1 D.id_paciente, E.nombre_enfermedad, D.porcentaje_confianza, D.ruta_imagen_procesada
                FROM Diagnosticos D
                JOIN Enfermedades E ON D.id_enfermedad = E.id_enfermedad
                JOIN Pacientes P ON D.id_paciente = P.id_paciente
                WHERE P.id_usuario = ?
                ORDER BY D.fecha_analisis DESC
            """
            cursor.execute(query_last, (current_user.id,))
            
        row = cursor.fetchone()
        if row:
            res = {
                "id_paciente": row[0],
                "diagnostico": row[1],
                "confianza": row[2],
                "ruta": row[3].replace('static/', '').replace('\\', '/')
            }

    conn.close()

    if not res:
        flash("No se encontró el reporte solicitado.")
        return redirect(url_for('dashboard'))
        
    return render_template('reporte.html', res=res)

# RUTA 1: Para mostrar la página con el formulario (La que pide el Sidebar)
@app.route('/subir-examen', methods=['GET'])
@login_required
def subir_examen():
    return render_template('subir_examen.html')

# RUTA 2: Tu función actual para procesar el envío (POST)
@app.route('/enviar-solicitud', methods=['POST'])
@login_required
def enviar_solicitud():
    if 'radiografia' not in request.files:
        flash("No se seleccionó ninguna imagen")
        return redirect(url_for('subir_examen'))
    
    file = request.files['radiografia']
    comentario = request.form.get('mensaje_paciente')

    # Captura de nuevos datos del formulario de síntomas
    # Convertimos 'on' -> 1 y None -> 0
    fiebre = 1 if request.form.get('fiebre') else 0
    tos = 1 if request.form.get('tos') else 0
    dolor = 1 if request.form.get('dolor') else 0
    respiracion = 1 if request.form.get('respiracion') else 0
    fumador = 1 if request.form.get('fumador') else 0
    edad = request.form.get('edad')

    if file and file.filename != '':
        conn = get_db_connection()
        cursor = conn.cursor()
        
        try:
            # 1. Obtener datos del paciente
            cursor.execute("SELECT id_paciente, nombre FROM Pacientes WHERE id_usuario = ?", (current_user.id,))
            paciente = cursor.fetchone()
            
            if not paciente:
                flash("Perfil de paciente no encontrado.")
                return redirect(url_for('dashboard'))

            id_p = paciente[0]
            nombre_paciente = "".join(paciente[1].split())

            # 2. Generar nombre de archivo seguro
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            suffix = secrets.token_hex(3)
            ext = file.filename.rsplit('.', 1)[1].lower()
            nombre_archivo = f"{nombre_paciente}_{timestamp}_{suffix}.{ext}"

            # 3. Guardar físicamente la imagen
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo))

            # 4. INSERTAR EN TABLA SOLICITUDES
            # Usamos OUTPUT INSERTED.id_solicitud para obtener el ID recién creado
            cursor.execute("""
                INSERT INTO Solicitudes (id_paciente, ruta_imagen_original, mensaje_paciente, estado, fecha_solicitud)
                OUTPUT INSERTED.id_solicitud
                VALUES (?, ?, ?, 'Pendiente', GETDATE())
            """, (id_p, nombre_archivo, comentario))
            
            id_solicitud_nueva = cursor.fetchone()[0]

            # 5. INSERTAR EN TABLA SINTOMAS_PACIENTES
            cursor.execute("""
                INSERT INTO Sintomas_Pacientes 
                (id_solicitud, tiene_fiebre, tos_cronica, dolor_pecho, dificultad_respiratoria, edad_paciente, es_fumador)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (id_solicitud_nueva, fiebre, tos, dolor, respiracion, edad, fumador))
            
            conn.commit()
            flash("Solicitud y perfil clínico enviados con éxito.", "success")
            
        except Exception as e:
            if conn: conn.rollback()
            print(f"DEBUG ERROR: {e}")
            flash("Error al procesar la solicitud.")
        finally:
            if conn: conn.close()

    return redirect(url_for('historial'))

@app.route('/analizar-solicitud-directa/<int:id_solicitud>')
@login_required
@especialista_required
def analizar_solicitud_directa(id_solicitud):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Buscamos la solicitud y verificamos que esté PENDIENTE
    cursor.execute("""
        SELECT id_paciente, ruta_imagen_original, estado 
        FROM Solicitudes 
        WHERE id_solicitud = ?
    """, (id_solicitud,))
    
    solicitud = cursor.fetchone()

    if not solicitud:
        conn.close()
        flash("La solicitud no existe.", "error")
        return redirect(url_for('bandeja_solicitudes'))
    
    if solicitud[2] == 'Procesado':
        conn.close()
        flash("Esta solicitud ya fue analizada previamente.")
        return redirect(url_for('reporte', id_paciente=solicitud[0]))

    # 2. ACTUALIZAMOS EL ESTADO a 'Procesado' antes de ir a la IA
    try:
        cursor.execute("""
            UPDATE Solicitudes 
            SET estado = 'Procesado' 
            WHERE id_solicitud = ?
        """, (id_solicitud,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Error al actualizar estado: {e}")
    finally:
        conn.close()

    # 3. Preparamos la sesión para el motor de IA
    id_paciente = solicitud[0]
    nombre_archivo = solicitud[1]
    filepath_fisico = os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo)

    session['image_path'] = filepath_fisico
    session['archivo_nombre'] = nombre_archivo
    session['paciente_analizado_id'] = id_paciente
    
    # 4. Saltamos a la animación de carga
    return redirect(url_for('ia_analysis'))


if __name__ == '__main__':
    app.run(debug=True, port=8080)