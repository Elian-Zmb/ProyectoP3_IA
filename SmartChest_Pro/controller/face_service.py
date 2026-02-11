from deepface import DeepFace
import cv2
import os

def verificar_biometria(foto_capturada_path, foto_referencia_path):
    """
    Compara la foto tomada por la webcam con la foto guardada del especialista.
    """
    try:
        # DeepFace.verify hace todo el trabajo pesado
        resultado = DeepFace.verify(
            img1_path = foto_capturada_path, 
            img2_path = foto_referencia_path,
            model_name = "VGG-Face", # Modelo estándar muy confiable
            enforce_detection = True
        )
        return resultado["verified"] # Retorna True o False
    except Exception as e:
        print(f"Error en biometría: {e}")
        return False