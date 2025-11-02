from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from rembg import remove, new_session
from PIL import Image, ImageFilter
import io
import os

app = Flask(__name__)
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Initialiser les sessions pour différents modèles
# u2net - Bon équilibre entre vitesse et qualité
# u2netp - Plus rapide mais moins précis
# u2net_human_seg - Optimisé pour les personnes
# isnet-general-use - Meilleure qualité (plus lent)
sessions = {
    'u2net': new_session('u2net'),
    'isnet': new_session('isnet-general-use'),
    'human': new_session('u2net_human_seg')
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def post_process_image(image, alpha_matting=False, alpha_matting_foreground_threshold=240,
                       alpha_matting_background_threshold=10, alpha_matting_erode_size=10):
    """Post-traitement pour améliorer les bords"""
    if alpha_matting:
        # Appliquer un léger flou pour adoucir les bords
        image = image.filter(ImageFilter.GaussianBlur(radius=0.5))
    return image

@app.route('/api/health', methods=['GET'])
def health_check():
    """Vérifier que l'API fonctionne"""
    return jsonify({'status': 'ok', 'message': 'API is running'})

@app.route('/api/models', methods=['GET'])
def get_models():
    """Liste des modèles disponibles"""
    return jsonify({
        'models': [
            {
                'id': 'u2net',
                'name': 'U2-Net (Recommandé)',
                'description': 'Bon équilibre entre vitesse et qualité pour tous types d\'images'
            },
            {
                'id': 'isnet',
                'name': 'IS-Net (Haute qualité)',
                'description': 'Meilleure qualité, particulièrement pour les détails fins (plus lent)'
            },
            {
                'id': 'human',
                'name': 'U2-Net Human',
                'description': 'Optimisé pour les portraits et personnes'
            }
        ]
    })

@app.route('/api/remove-background', methods=['POST'])
def remove_background():
    """Endpoint principal pour supprimer l'arrière-plan avec options avancées"""
    
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed. Use PNG, JPG, JPEG or WEBP'}), 400
    
    # Récupérer les paramètres
    model_name = request.form.get('model', 'u2net')
    alpha_matting = request.form.get('alpha_matting', 'false').lower() == 'true'
    post_process = request.form.get('post_process', 'true').lower() == 'true'
    
    try:
        # Lire l'image
        input_image = Image.open(file.stream)
        
        # Convertir en RGB si nécessaire
        if input_image.mode != 'RGB':
            input_image = input_image.convert('RGB')
        
        # Sélectionner la session appropriée
        session = sessions.get(model_name, sessions['u2net'])
        
        # Supprimer l'arrière-plan avec paramètres optimisés
        output_image = remove(
            input_image,
            session=session,
            alpha_matting=alpha_matting,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=10,
            alpha_matting_erode_size=10
        )
        
        # Post-traitement si demandé
        if post_process and alpha_matting:
            output_image = post_process_image(output_image, alpha_matting=True)
        
        # Convertir en bytes pour l'envoi
        img_io = io.BytesIO()
        output_image.save(img_io, 'PNG', optimize=True)
        img_io.seek(0)
        
        return send_file(
            img_io,
            mimetype='image/png',
            as_attachment=True,
            download_name='no_background.png'
        )
    
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"ERROR: {error_detail}")
        return jsonify({'error': f'Error processing image: {str(e)}'}), 500

@app.route('/api/remove-background-preview', methods=['POST'])
def remove_background_preview():
    """Endpoint pour obtenir une prévisualisation avec options avancées"""
    
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 400
    
    # Récupérer les paramètres
    model_name = request.form.get('model', 'u2net')
    alpha_matting = request.form.get('alpha_matting', 'false').lower() == 'true'
    post_process = request.form.get('post_process', 'true').lower() == 'true'
    
    try:
        input_image = Image.open(file.stream)
        
        # Convertir en RGB si nécessaire
        if input_image.mode != 'RGB':
            input_image = input_image.convert('RGB')
        
        # Sélectionner la session appropriée
        session = sessions.get(model_name, sessions['u2net'])
        
        # Supprimer l'arrière-plan avec paramètres optimisés
        output_image = remove(
            input_image,
            session=session,
            alpha_matting=alpha_matting,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=10,
            alpha_matting_erode_size=10
        )
        
        # Post-traitement si demandé
        if post_process and alpha_matting:
            output_image = post_process_image(output_image, alpha_matting=True)
        
        img_io = io.BytesIO()
        output_image.save(img_io, 'PNG', optimize=True)
        img_io.seek(0)
        
        return send_file(img_io, mimetype='image/png')
    
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"ERROR: {error_detail}")
        return jsonify({'error': f'Error processing image: {str(e)}'}), 500

if __name__ == '__main__':
    print("🚀 Initialisation des modèles IA...")
    print("✅ Backend prêt!")
    app.run(debug=True, host='0.0.0.0', port=5000)