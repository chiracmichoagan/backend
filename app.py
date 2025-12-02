# app.py
from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from rembg import remove, new_session
from PIL import Image
import io
import os
from utils import allowed_file, estimate_image_type, refine_alpha, remove_small_islands

app = Flask(__name__)
CORS(app)

# Charger sessions pour différents modèles (chargement global une seule fois)
# Remarque : les noms de modèles doivent être supportés par ta version de rembg.
SESSIONS = {
    "general": new_session("isnet-general-use"),
    "human": new_session("u2net_human_seg"),
    "product": new_session("u2netp")
}

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status":"ok"})

@app.route("/api/remove-background", methods=["POST"])
def remove_background():
    if "image" not in request.files:
        return jsonify({"error":"No image file provided"}), 400
    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error":"No file selected"}), 400
    if not allowed_file(file.filename):
        return jsonify({"error":"File type not allowed"}), 400

    try:
        img = Image.open(file.stream).convert("RGBA")

        # 1) Estimer le type d'image
        img_type = estimate_image_type(img)  # 'human'|'product'|'general'
        if img_type == "human":
            session = SESSIONS["human"]
        elif img_type == "product":
            session = SESSIONS["product"]
        else:
            session = SESSIONS["general"]

        # 2) Remove background (segmentation)
        # rembg accepte bytes ou PIL; on fournit le PIL
        result = remove(img, session=session)  # retourne PIL Image ou bytes selon rembg -> tester

        # garantir format PIL Image
        if isinstance(result, bytes):
            result = Image.open(io.BytesIO(result)).convert("RGBA")
        else:
            result = result.convert("RGBA")

        # 3) Post-traitement : raffiner les bords
        result = refine_alpha(result, blur_radius=2, threshold=10)
        result = remove_small_islands(result, min_area=80)

        # 4) Option : améliorer contraste / nettoyer les halos (simple)
        # (on évite de supprimer pixels couleur de l'objet : laisser semi-transparence)

        # 5) Export PNG to bytes
        out_io = io.BytesIO()
        result.save(out_io, format="PNG")
        out_io.seek(0)

        return send_file(out_io, mimetype="image/png", as_attachment=True, download_name="no_bg.png")

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": "processing error", "detail": str(e)}), 500

@app.route('/api/remove-background-preview', methods=['POST'])
def remove_background_preview():
    """Endpoint pour obtenir une prévisualisation sans téléchargement"""
    
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 400
    
    try:
        input_image = Image.open(file.stream)
        output_image = remove(input_image)
         
        output_image = output_image.convert("RGBA")
        datas = output_image.getdata()
        newData = []
        for item in datas:
            # Changer les pixels presque blancs en transparents
            if item[0] > 200 and item[1] > 200 and item[2] > 200:
                newData.append((255, 255, 255, 0))  # Pixel transparent
            else:
                newData.append(item)
        output_image.putdata(newData)
        # Ajouter un fond blanc pour supprimer les zones transparentes restantes
        # background = Image.new("RGBA", output_image.size, (255, 255, 255, 255))
        # clean_image = Image.alpha_composite(background, output_image)
        
        img_io = io.BytesIO()
        output_image.save(img_io, 'PNG')
        img_io.seek(0)
        
        return send_file(img_io, mimetype='image/png')
    
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"ERROR: {error_detail}")
        return jsonify({'error': f'Error processing image: {str(e)}'}), 500

if __name__ == "__main__":
    # en dev
    app.run(host="0.0.0.0", port=5000, debug=True)
