import os
import cv2
import numpy as np
import tensorflow as tf
from keras.models import load_model

# 1. Ajuste de Rutas y Carga
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, 'SmartChest_V2_Multimodal.keras')

# Cargamos el modelo (Asegúrate de que el archivo .keras esté en la raíz)
model = load_model(MODEL_PATH)

def preprocess_image(path):
    """Preprocesa la imagen al tamaño de DenseNet121 (224x224)"""
    img = cv2.imread(path)
    img = cv2.resize(img, (224, 224)) # Cambiado de 150 a 224
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_array = img.astype('float32') / 255.0
    return np.expand_dims(img_array, axis=0)

def preprocess_clinical_data(sintomas_dict):
    """
    Convierte el diccionario de síntomas en un vector normalizado para la IA.
    Input: {'fiebre': 1, 'tos': 0, 'dolor': 1, 'resp': 1, 'edad': 45, 'fumador': 0}
    """
    vector = [
        float(sintomas_dict.get('fiebre', 0)),
        float(sintomas_dict.get('tos', 0)),
        float(sintomas_dict.get('dolor', 0)),
        float(sintomas_dict.get('resp', 0)),
        float(sintomas_dict.get('edad', 30)) / 100.0, # Normalización de edad
        float(sintomas_dict.get('fumador', 0))
    ]
    return np.expand_dims(np.array(vector, dtype='float32'), axis=0)

def generate_gradcam(img_array, clinical_array, model, last_conv_layer_name="relu"):
    """
    Genera el mapa de calor adaptado a un modelo de múltiples entradas.
    En DenseNet121, la última capa útil suele llamarse 'relu' (antes del GlobalAveragePooling).
    """
    # Definimos un modelo que saca la capa conv y la predicción final
    grad_model = tf.keras.models.Model(
        [model.inputs], 
        [model.get_layer(last_conv_layer_name).output, model.output]
    )

    with tf.GradientTape() as tape:
        # IMPORTANTE: Pasamos ambas entradas como un diccionario
        inputs = {
            "entrada_imagen": img_array,
            "entrada_clinica": clinical_array
        }
        last_conv_layer_output, preds = grad_model(inputs)
        pred_index = tf.argmax(preds[0])
        class_channel = preds[:, pred_index]

    # Gradientes de la clase respecto a la capa convolucional
    grads = tape.gradient(class_channel, last_conv_layer_output)
    pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))

    last_conv_layer_output = last_conv_layer_output[0]
    heatmap = last_conv_layer_output @ pooled_grads[..., tf.newaxis]
    heatmap = tf.squeeze(heatmap)

    # Normalización del heatmap
    heatmap = tf.maximum(heatmap, 0) / tf.math.reduce_max(heatmap)
    return heatmap.numpy()