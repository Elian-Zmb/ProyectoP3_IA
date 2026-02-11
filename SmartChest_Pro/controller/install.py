import subprocess
import sys

def instalar_librerias():
    # Lista de librerías necesarias
    librerias = [
        "flask", 
        "flask-login", 
        "pyodbc", 
        "werkzeug", 
        "opencv-python", 
        "tensorflow", 
        "deepface"
    ]
    
    print(f"--- Iniciando instalación en: {sys.executable} ---")
    
    for lib in librerias:
        print(f"Instalando {lib}...")
        # Ejecuta: python -m pip install [libreria]
        subprocess.check_call([sys.executable, "-m", "pip", "install", lib])
    
    print("\n✅ Todas las librerías se han instalado correctamente.")

if __name__ == "__main__":
    instalar_librerias()