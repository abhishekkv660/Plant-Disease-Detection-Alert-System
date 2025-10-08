import numpy as np
import sys
from tensorflow import keras
from PIL import Image

# Load the trained model
MODEL_PATH = "plant_scan.h5"
model = keras.models.load_model(MODEL_PATH)

# Define the class names
class_names = [
    "Potato___Early_blight", "Potato___Late_blight", "Potato___healthy",
    "Tomato___Bacterial_spot", "Tomato___Early_blight", "Tomato___Late_blight",
    "Tomato___Leaf_Mold", "Tomato___Septoria_leaf_spot", "Tomato___Spider_mites_Two-spotted_spider_mite",
    "Tomato___Target_Spot", "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus", "Tomato___healthy"
]

# Function to preprocess image
def process_image(img_path):
    try:
        image = Image.open(img_path).convert('RGB')  # Ensure RGB mode
        image = image.resize((256, 256))  # Resize to match model input
        image_array = np.array(image) / 255.0  # Normalize
        img_batch = np.expand_dims(image_array, axis=0)  # Add batch dimension
        return img_batch
    except Exception as e:
        print(f"Error loading image: {e}")
        sys.exit(1)

# Prediction function
def predict(model, img_batch):
    predictions = model.predict(img_batch)
    predicted_index = np.argmax(predictions[0])
    predicted_class = class_names[predicted_index]
    confidence = round(100 * np.max(predictions[0]), 2)
    
    print("\nRaw Prediction Scores:", predictions[0])  # Debugging output
    return predicted_class, confidence

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test.py <image_path>")
        sys.exit(1)
    
    image_path = sys.argv[1]
    try:
        # Process image
        img_batch = process_image(image_path)
        
        # Make prediction
        predicted_class, confidence = predict(model, img_batch)
        
        # Print result
        print(f"Predicted Class: {predicted_class}")
        print(f"Confidence: {confidence}%")
    except Exception as e:
        print(f"Error processing image: {e}")