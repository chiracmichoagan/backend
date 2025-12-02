# utils.py
import cv2
import numpy as np
from PIL import Image, ImageFilter

ALLOWED_EXT = {'png','jpg','jpeg','webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXT

def image_to_np(img_pil: Image.Image):
    return np.array(img_pil.convert("RGB"))

def estimate_image_type(pil_img: Image.Image):
    """
    Heuristique simple pour détecter si l'image contient une personne ou un produit.
    Retour: 'human' | 'product' | 'general'
    """
    img = image_to_np(pil_img)
    h, w, _ = img.shape

    # 1) Detecter visage via Haar cascade (rapide, heuristique)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30,30))
    if len(faces) > 0:
        return "human"

    # 2) Analyse contraste fond/objet : si contraste fort -> produit probable
    # calculer l'histogramme de luminance
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    l = lab[:,:,0]
    std = l.std()
    mean = l.mean()
    # heuristique : produit sur fond uniforme -> faible std mais nette séparation -> product
    if std < 30 and (h*w) > 100*100:
        return "product"

    return "general"

def refine_alpha(pil_img_rgba: Image.Image, blur_radius=2, threshold=10):
    """
    Raffine le canal alpha : lissage des bords + suppression de petits artefacts.
    - blur_radius : flou appliqué sur le masque alpha
    - threshold : seuil pour binariser (0-255)
    """
    rgba = pil_img_rgba.convert("RGBA")
    r,g,b,a = rgba.split()

    # Convert alpha to numpy
    alpha = np.array(a).astype(np.uint8)

    # appliquer un léger flou pour adoucir les bords
    pil_alpha = Image.fromarray(alpha)
    pil_alpha = pil_alpha.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    # Re-binariser avec seuil adaptatif faible pour garder semi-transparence
    alpha_np = np.array(pil_alpha)
    # suppression des petits artefacts via ouverture morpho
    kernel = np.ones((3,3), np.uint8)
    alpha_np = cv2.morphologyEx(alpha_np, cv2.MORPH_OPEN, kernel)

    # remettre canal alpha
    new_alpha = Image.fromarray(alpha_np)
    rgba.putalpha(new_alpha)
    return rgba

def remove_small_islands(pil_img_rgba: Image.Image, min_area=100):
    """
    Supprime petites zones alpha isolées (artefacts).
    """
    rgba = pil_img_rgba.convert("RGBA")
    arr = np.array(rgba)
    alpha = arr[:,:,3]
    # trouver contours connected components
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats((alpha>0).astype(np.uint8), connectivity=8)
    cleaned = np.zeros_like(alpha)
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        if area >= min_area:
            cleaned[labels==i] = 255
    arr[:,:,3] = cleaned
    return Image.fromarray(arr)
