"""
EatWise — Backend Principal (BaseDeDatosUsuarios.py)

Este archivo es el corazon de nuestro trabajo. Lo que hace que todo funcione. 
Implementa la API backend de EatWise, desarrollada con Flask y SQLite.
Gestiona el registro y autenticación de usuarios, sus métricas corporales y planes
nutricionales personalizados, además de conectarse con la API pública de Open Food Facts
para analizar alimentos según sus valores nutricionales y restricciones personales
(veganismo, intolerancia a la lactosa, celiaquía, etc.).

CORS (Cross-Origin Resource Sharing) permite que el frontend de EatWise —que se ejecuta
en un dominio o puerto distinto— pueda comunicarse con este servidor Flask sin que el
navegador bloquee las solicitudes por políticas de seguridad. En este proyecto se usa
una configuración simple que habilita el intercambio de datos entre el frontend (HTML, JS y CSS)
y el backend local.
"""

import sqlite3, requests, re, unicodedata
from flask import Flask, jsonify, request

app = Flask(__name__)

# CORS simple
@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response

import os
DB_PATH = os.path.join(os.path.dirname(__file__), "eatwise.db") #Esto significa “buscá el archivo eatwise.db en la misma carpeta donde está este archivo .py", nos ayudamos con IA para lograr esto de que la BDD funcione al 100%
print("📂 Base de datos usada:", os.path.abspath(DB_PATH))

def crearTabla():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS usuarios (
        usuario TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        nombre TEXT,
        objetivo TEXT,
        restricciones TEXT,
        peso REAL,
        altura REAL,
        planpremium BOOLEAN
    )''')
    con.commit(); con.close()

crearTabla()

# Usuarios 
@app.route('/usuarios', methods=['POST'])
def registro_usuario():
    data = request.get_json()
    required = ['usuario','password','nombre','objetivo','restricciones','peso','altura','planpremium']
    if not all(k in data for k in required):
        return jsonify({'error':'Datos incompletos'}), 400
    try:
        con = sqlite3.connect(DB_PATH)
        cur = con.cursor()
        plan = str(data['planpremium']).strip().lower() in ['1','true','si','sí','yes','y','s','premium']
        cur.execute('''INSERT INTO usuarios (usuario, password, nombre, objetivo, restricciones, peso, altura, planpremium) 
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                       (data['usuario'], data['password'], data['nombre'], data['objetivo'], data['restricciones'],
                        data['peso'], data['altura'], 1 if plan else 0))
        con.commit(); con.close()
        return jsonify({'mensaje':'Usuario creado'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error':'Usuario ya existente'}), 409

@app.route('/usuarios', methods=['GET'])
def listar_usuarios():
    con = sqlite3.connect(DB_PATH); cur = con.cursor()
    cur.execute('SELECT * FROM usuarios')
    cols = [d[0] for d in cur.description]; rows = cur.fetchall(); con.close()
    return jsonify([{cols[i]: r[i] for i in range(len(cols))} for r in rows])

@app.route('/usuarios/<usuario>', methods=['GET'])
def buscar_usuario(usuario):
    con = sqlite3.connect(DB_PATH); cur = con.cursor()
    cur.execute('SELECT * FROM usuarios WHERE usuario=?',(usuario,))
    row = cur.fetchone(); cols = [d[0] for d in cur.description] if cur.description else []; con.close()
    if not row: return jsonify({'error':'Usuario no encontrado'}), 404
    return jsonify({cols[i]: row[i] for i in range(len(cols))})


# Endpoint para eliminar un usuario

# Se implementa el método DELETE para cumplir con el uso de los cuatro verbos HTTP
# principales (GET, POST, PUT y DELETE). Permite eliminar un usuario de la base
# de datos por su nombre de usuario. Si el usuario no existe, devuelve un error 404.
@app.route('/usuarios/<usuario>', methods=['DELETE'])
def eliminar_usuario(usuario):
    """Elimina un usuario existente de la base de datos."""
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute('DELETE FROM usuarios WHERE usuario=?', (usuario,))
    con.commit()
    filas = cur.rowcount
    con.close()
    if filas:
        return jsonify({'mensaje': 'Usuario eliminado correctamente'}), 200
    else:
        return jsonify({'error': 'Usuario no encontrado'}), 404

@app.route('/usuarios/<usuario>/objetivo', methods=['PUT'])
def cambio_objetivo(usuario):
    nuevo = request.json.get('objetivo')
    con = sqlite3.connect(DB_PATH); cur = con.cursor()
    cur.execute('UPDATE usuarios SET objetivo=? WHERE usuario=?',(nuevo,usuario))
    con.commit(); ch = cur.rowcount; con.close()
    return (jsonify({'mensaje':'Objetivo actualizado'}),200) if ch else (jsonify({'error':'Usuario no encontrado'}),404)

@app.route('/usuarios/<usuario>/planpremium', methods=['PUT'])
def cambio_plan(usuario):
    plan = request.json.get('planpremium')
    val = 1 if str(plan).strip().lower() in ['1','true','si','sí','yes','y','s','premium'] else 0
    con = sqlite3.connect(DB_PATH); cur = con.cursor()
    cur.execute('UPDATE usuarios SET planpremium=? WHERE usuario=?',(val,usuario))
    con.commit(); ch = cur.rowcount; con.close()
    return (jsonify({'mensaje':'Plan actualizado'}),200) if ch else (jsonify({'error':'Usuario no encontrado'}),404)


# Llamo api: -Open Food Facts-
OFF_SEARCH = 'https://world.openfoodfacts.org/cgi/search.pl'

def normalizar_query(q:str)->str:
    q = (q or '').strip().lower()
    q = unicodedata.normalize('NFKD', q).encode('ascii','ignore').decode('ascii')
    q = re.sub(r'\s+', ' ', q)
    if q.endswith('s'): q = q[:-1]  # oreos -> oreo
    return q

ALIMENTOS_BASICOS = {
    'manzana': {'proteina_100g': 0.3, 'carbo_100g': 14.0, 'grasas_100g': 0.2},
    'kiwi': {'proteina_100g': 0.3, 'carbo_100g': 14.0, 'grasas_100g': 0.2},
    'frutilla': {'proteina_100g': 0.3, 'carbo_100g': 14.0, 'grasas_100g': 0.2},
    'mandarina': {'proteina_100g': 0.3, 'carbo_100g': 14.0, 'grasas_100g': 0.2},
    'banana': {'proteina_100g': 1.1, 'carbo_100g': 23.0, 'grasas_100g': 0.3},
    'pera': {'proteina_100g': 0.4, 'carbo_100g': 15.0, 'grasas_100g': 0.2},
    'naranja': {'proteina_100g': 0.9, 'carbo_100g': 12.0, 'grasas_100g': 0.1},
    'arroz blanco': {'proteina_100g': 2.7, 'carbo_100g': 28.0, 'grasas_100g': 0.3},
    'pollo': {'proteina_100g': 31.0, 'carbo_100g': 0.0, 'grasas_100g': 3.6},
    'pechuga de pollo': {'proteina_100g': 31.0, 'carbo_100g': 0.0, 'grasas_100g': 3.6},
    'huevo': {'proteina_100g': 13.0, 'carbo_100g': 1.1, 'grasas_100g': 10.0},
    'carne vacuna': {'proteina_100g': 26.0, 'carbo_100g': 0.0, 'grasas_100g': 15.0},
    'asado': {'proteina_100g': 26.0, 'carbo_100g': 0.0, 'grasas_100g': 15.0},
    'carne': {'proteina_100g': 26.0, 'carbo_100g': 0.0, 'grasas_100g': 15.0},
    'bife de chorizo': {'proteina_100g': 26.0, 'carbo_100g': 0.0, 'grasas_100g': 15.0},
    'pescado': {'proteina_100g': 20.0, 'carbo_100g': 0.0, 'grasas_100g': 5.0},
    'lechuga': {'proteina_100g': 1.4, 'carbo_100g': 2.9, 'grasas_100g': 0.2},
    'tomate': {'proteina_100g': 0.9, 'carbo_100g': 3.9, 'grasas_100g': 0.2},
    'zanahoria': {'proteina_100g': 0.9, 'carbo_100g': 10.0, 'grasas_100g': 0.2},
    'papa': {'proteina_100g': 2.0, 'carbo_100g': 17.0, 'grasas_100g': 0.1},
    'avena': {'proteina_100g': 13.0, 'carbo_100g': 67.0, 'grasas_100g': 6.5},
    'almendra': {'proteina_100g': 21.0, 'carbo_100g': 22.0, 'grasas_100g': 49.0},

    "leche entera": {"proteina_100g": 3.2, "carbo_100g": 4.7, "grasas_100g": 3.5},
    "yogur natural": {"proteina_100g": 3.5, "carbo_100g": 4.7, "grasas_100g": 3.3},
    "queso fresco": {"proteina_100g": 11.0, "carbo_100g": 3.0, "grasas_100g": 10.0},
    "pan integral": {"proteina_100g": 8.0, "carbo_100g": 49.0, "grasas_100g": 3.0},
    "lentejas (cocidas)": {"proteina_100g": 9.0, "carbo_100g": 20.0, "grasas_100g": 0.4},
    "garbanzos (cocidos)": {"proteina_100g": 8.9, "carbo_100g": 27.4, "grasas_100g": 2.6},
    "frijoles/porotos negros (cocidos)": {"proteina_100g": 7.5, "carbo_100g": 21.5, "grasas_100g": 0.5},
    "aceite de oliva": {"proteina_100g": 0.0, "carbo_100g": 0.0, "grasas_100g": 100.0},
    "brócoli (cocido)": {"proteina_100g": 2.8, "carbo_100g": 6.6, "grasas_100g": 0.4},
    "espinaca (cocida)": {"proteina_100g": 3.0, "carbo_100g": 3.6, "grasas_100g": 0.4},
    "pimiento rojo": {"proteina_100g": 1.0, "carbo_100g": 6.0, "grasas_100g": 0.3},
    "pasta (integral, cocida)": {"proteina_100g": 5.0, "carbo_100g": 25.0, "grasas_100g": 1.0},
    "atún en lata": {"proteina_100g": 25.0, "carbo_100g": 0.0, "grasas_100g": 1.0}
}

def buscar_en_off(query: str):
    """
    Versión robusta y práctica de búsqueda en Open Food Facts.
    Prioriza:
    1) Coincidencia por nombre (todas o casi todas las palabras).
    2) Que tenga lista de ingredientes.
    3) Que tenga datos nutricionales básicos.
    Si la API falla o demora, devuelve el fallback más cercano.
    """
    q = normalizar_query(query)
    mirrors = [
        "https://ar.openfoodfacts.org/cgi/search.pl",
        "https://world.openfoodfacts.org/cgi/search.pl",
        "https://es.openfoodfacts.org/cgi/search.pl"
    ]

    params = {
        "action": "process",
        "json": 1,
        "search_terms": q,
        "search_simple": 1,
        "page_size": 40
    }

    productos = []
    for url in mirrors:
        try:
            r = requests.get(url, params=params, timeout=12)
            if r.status_code == 200:
                data = r.json()
                productos = data.get("products", [])
                if productos:
                    break
        except Exception as e:
            print(f"⚠️ Error con {url}: {e}")
            continue

    # Si no hay productos válidos
    if not productos:
        print("⚠️ No se encontraron productos válidos, usando fallback.")
        return FALLBACK.get(q) or {
            'nombre': q,
            'proteina_100g': 0,
            'carbo_100g': 0,
            'grasas_100g': 0,
            'gluten_tags': [],
            'lactosa_tags': [],
            'ingredients_text': ''
        }

    mejor = None
    mejor_score = -1
    palabras = q.split()

    for p in productos:
        nombre = (p.get("product_name") or "").lower()
        if not nombre:
            continue

        ingredientes = (p.get("ingredients_text_es") or p.get("ingredients_text") or "").lower()
        nutr = p.get("nutriments", {}) or {}

        # Requerimos ingredientes, y al menos una macronutriente
        if not ingredientes or not any(nutr.get(k) for k in ["proteins_100g", "carbohydrates_100g", "fat_100g"]):
            continue

        # Coincidencia flexible (cuenta cuántas palabras del query aparecen)
        coincidencias = sum(1 for pal in palabras if pal in nombre)
        score = coincidencias / len(palabras)

        # Penaliza nombres genéricos 
        if any(bad in nombre for bad in ["dulce", "yogur", "queso", "postre", "manteca"]):
            score *= 0.5

        # Da un bonus si empieza con la palabra clave principal
        if nombre.startswith(palabras[0]):
            score += 0.2

        if score > mejor_score:
            mejor_score = score
            mejor = p

    if not mejor:
        print("⚠️ Ningún producto con ingredientes válidos, usando fallback.")
        return FALLBACK.get(q) or {
            'nombre': q,
            'proteina_100g': 0,
            'carbo_100g': 0,
            'grasas_100g': 0,
            'gluten_tags': [],
            'lactosa_tags': [],
            'ingredients_text': ''
        }

    nutr = mejor.get("nutriments", {})
    return {
        "nombre": mejor.get("product_name") or q,
        "proteina_100g": float(nutr.get("proteins_100g") or 0),
        "carbo_100g": float(nutr.get("carbohydrates_100g") or 0),
        "grasas_100g": float(nutr.get("fat_100g") or 0),
        "gluten_tags": mejor.get("ingredients_analysis_tags", []),
        "lactosa_tags": mejor.get("allergens_tags", []),
        "ingredients_text": mejor.get("ingredients_text_es") or mejor.get("ingredients_text") or ""
    }


# Fallback mínimo si OFF no trae resultados 
FALLBACK = {
    'pechuga de pollo': {'proteina_100g':31.0,'carbo_100g':0.0,'grasas_100g':3.6,'gluten_tags':['en:gluten-free'],'lactosa_tags':[]},
    'manzana': {'proteina_100g':0.3,'carbo_100g':14.0,'grasas_100g':0.2,'gluten_tags':['en:gluten-free'],'lactosa_tags':[]},
    'arroz blanco': {'proteina_100g':2.7,'carbo_100g':28.0,'grasas_100g':0.3,'gluten_tags':['en:gluten-free'],'lactosa_tags':[]},
}

def es_apto(restr, tags_gluten, tags_lactosa, nombre_alimento=None, ingredientes_texto=None):
    restr = (restr or '').lower()
    nombre = (nombre_alimento or '').lower()
    ingredientes = (ingredientes_texto or '').lower()
    tags_gluten = tags_gluten or []
    tags_lactosa = tags_lactosa or []

    # CELÍACOS
    if 'gluten' in restr:
        palabras_gluten = ['harina', 'trigo', 'cebada', 'centeno', 'malta', 'gluten']
        if any(p in nombre for p in palabras_gluten) or any(p in ingredientes for p in palabras_gluten):
            return False, 'Contiene gluten'
        if not any('gluten-free' in t or 'gluten_free' in t for t in tags_gluten):
            return False, 'No se confirma libre de gluten'

    # INTOLERANCIA A LA LACTOSA
    if 'lact' in restr:
        palabras_lactosa = ['leche', 'queso', 'manteca', 'crema', 'yogur', 'lácteo']
        if any(p in nombre for p in palabras_lactosa) or any(p in ingredientes for p in palabras_lactosa):
            return False, 'Contiene lácteos, lactosa o derivados'
        if any('milk' in t or 'lactose' in t or 'dairy' in t for t in tags_lactosa):
            return False, 'Contiene lactosa según etiquetas'

    # VEGANOS
    if 'vegano' in restr or 'vegana' in restr:
        # Evitamos falsos positivos (si dice “vegetal”, “soja”, “legumbre”, etc., lo dejamos pasar)
        palabras_no_veganas = [
            'carne', 'pollo', 'pescado', 'jamon', 'jamón', 'chorizo', 'cerdo',
            'queso', 'huevo', 'leche', 'miel', 'manteca', 'yogur', 'lácteo',
            'paty', 'salame', 'bovino', 'vacuno', 'animal'
        ]
        permitidas = ['soja', 'tofu', 'legumbre', 'vegetal', 'plant', 'vegano', 'vegana']
        # Si hay alguna palabra de origen animal → no apto
        if any(p in nombre for p in palabras_no_veganas) or any(p in ingredientes for p in palabras_no_veganas):
            # pero si también hay palabras permitidas, lo dejamos pasar
            if not any(p in nombre for p in permitidas) and not any(p in ingredientes for p in permitidas):
                return False, 'Contiene o puede contener ingredientes de origen animal'

        # Si las etiquetas dicen "non-vegan" → no apto
        if any('non-vegan' in t for t in tags_gluten + tags_lactosa):
            return False, 'Contiene ingredientes no veganos'
        # Pero si solo dice "vegetarian", lo dejamos pasar
        # (a veces el API pone "vegetarian" aunque sea vegano)
        
    return True, ''


def generar_feedback(objetivo, restr, macros, apto, nombre_alimento):
    # Si no es apto por restricciones
    if not apto:
        return "⚠️ Este alimento no se ajusta a tus restricciones, evitá consumirlo."

    objetivo = (objetivo or '').lower()
    restr = (restr or '').lower()
    nombre = (nombre_alimento or '').lower()
    prot, carb, grasa = macros['proteina'], macros['carbohidratos'], macros['grasas']

    feedback = ""

     # Evaluar si el alimento es considerado no saludable
    if any(p in nombre for p in ['galleta', 'barrita', 'snack', 'dulce', 'frito','fritas']):
        feedback += "⚠️ Este alimento no es saludable, contiene altos niveles de azúcares o grasas. "


    
    # Objetivo: SALUD GENERAL
    
    if "salud" in objetivo:
        if any(p in nombre for p in [
            'galleta', 'oreo','rumba', 'barrita', 'snack', 'dulce', 'pastel',
            'torta', 'bebida', 'refresco', 'frita', 'chocolate', 'cereal'
        ]):
            feedback += "⚠️ No recomendable para una alimentación saludable. Alto en azúcares o ultraprocesado. "
        elif prot < 2 and carb > 15 and grasa > 10:
            feedback += "Moderá este alimento: bajo aporte nutritivo. "
        else:
            feedback += "✅ Buena elección para una alimentación saludable. "

    
    # Objetivo: BAJAR DE PESO
    
    elif "bajar" in objetivo or "peso" in objetivo:
        if grasa > 10 or carb > 20:
            feedback += "⚠️ Alto en grasas o carbohidratos, limitá su consumo. "
        elif prot > 10 and grasa < 5:
            feedback += "Excelente fuente proteica para tu déficit calórico. "
        else:
            feedback += "💪 Gran alimento. Pocas calorías y mucha fibra, es ideal para mantener tu déficit calórico. "

    
    #  Objetivo: GANAR MASA
    
    elif "ganar" in objetivo or "masa" in objetivo:
        if prot > 8:
            feedback += "💪 Ideal para ganar masa muscular. "
        else:
            feedback += "Podés combinarlo con una fuente proteica más fuerte. "
        if carb > 15:
            feedback += "Aporta energía útil para entrenamientos. "

    
    # Objetivo genérico
    
    else:
        feedback += "Buena elección general, mantené una dieta equilibrada. "

    
    # Restricciones adicionales
    
    if "vegano" in restr and prot < 5:
        feedback += " Sumá también alimentos como legumbres o tofu para equilibrar proteínas."
    if "gluten" in restr:
        if "gluten" in nombre:
            feedback += " ⚠️ Contiene gluten, evitá su consumo."
        else:
            feedback += " Apto para celíacos."
    if "lact" in restr:
        feedback += " Libre de lactosa, ideal para vos."

    return feedback.strip() or "Este alimento encaja con tu plan."

# -Endpoint central: /nutricion -

@app.route('/nutricion', methods=['GET'])
def nutricion():
    q = request.args.get('q', '').strip().lower()
    cantidad = float(request.args.get('cantidad', 100) or 100)
    usuario = request.args.get('usuario', type=str)
    if not q or not usuario:
        return jsonify({'error': 'Parámetros faltantes: q y usuario'}), 400

    # Traer usuario
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        'SELECT restricciones, planpremium, objetivo, peso, altura FROM usuarios WHERE usuario=?',
        (usuario,)
    )
    u = cur.fetchone()
    con.close()
    if not u:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    restr, planpremium, objetivo, peso, altura = u

    
    # Lista local de alimentos básicos que la api no tiene
    ALIMENTOS_BASICOS = {
        'manzana': {'proteina_100g': 0.3, 'carbo_100g': 14.0, 'grasas_100g': 0.2},
        'banana': {'proteina_100g': 1.1, 'carbo_100g': 23.0, 'grasas_100g': 0.3},
        'pera': {'proteina_100g': 0.4, 'carbo_100g': 15.0, 'grasas_100g': 0.2},
        'naranja': {'proteina_100g': 0.9, 'carbo_100g': 12.0, 'grasas_100g': 0.1},
        'arroz blanco': {'proteina_100g': 2.7, 'carbo_100g': 28.0, 'grasas_100g': 0.3},
        'pollo': {'proteina_100g': 31.0, 'carbo_100g': 0.0, 'grasas_100g': 3.6},
        'pechuga de pollo': {'proteina_100g': 31.0, 'carbo_100g': 0.0, 'grasas_100g': 3.6},
        'huevo': {'proteina_100g': 13.0, 'carbo_100g': 1.1, 'grasas_100g': 10.0},
        'carne vacuna': {'proteina_100g': 26.0, 'carbo_100g': 0.0, 'grasas_100g': 15.0},
        'pescado': {'proteina_100g': 20.0, 'carbo_100g': 0.0, 'grasas_100g': 5.0},
        'lechuga': {'proteina_100g': 1.4, 'carbo_100g': 2.9, 'grasas_100g': 0.2},
        'tomate': {'proteina_100g': 0.9, 'carbo_100g': 3.9, 'grasas_100g': 0.2},
        'zanahoria': {'proteina_100g': 0.9, 'carbo_100g': 10.0, 'grasas_100g': 0.2},
        'papa': {'proteina_100g': 2.0, 'carbo_100g': 17.0, 'grasas_100g': 0.1},
        'avena': {'proteina_100g': 13.0, 'carbo_100g': 67.0, 'grasas_100g': 6.5},
        'almendra': {'proteina_100g': 21.0, 'carbo_100g': 22.0, 'grasas_100g': 49.0}
    }

    prod = None
    nombre = normalizar_query(q)

    
    # Buscar primero en la lista local
    if nombre in ALIMENTOS_BASICOS:
        base = ALIMENTOS_BASICOS[nombre]
        prod = {
            'nombre': nombre,
            'proteina_100g': base['proteina_100g'],
            'carbo_100g': base['carbo_100g'],
            'grasas_100g': base['grasas_100g'],
            'gluten_tags': ['en:gluten-free'],
            'lactosa_tags': []
        }
    else:
        # Si no está en la lista - ir a Open Food Facts
        prod = buscar_en_off(q)
        if not prod:
            #key = normalizar_query(q)
            #prod = FALLBACK.get(key)
            feedback = "⚠️ Alimento no encontrado en la base de datos."
        else:
            feedback = ""

    if not prod:
        return jsonify({'error': 'No se encontró el alimento en la base local ni en Open Food Facts'}), 404

    
    # Calcular macros por cantidad ingresada
    factor = cantidad / 100.0
    macros = {
        'proteina': round(prod['proteina_100g'] * factor, 2),
        'carbohidratos': round(prod['carbo_100g'] * factor, 2),
        'grasas': round(prod['grasas_100g'] * factor, 2)
    }

    
    # Evaluar restricciones y feedback personalizado
    apto, motivo = es_apto(restr, prod.get('gluten_tags'),prod.get('lactosa_tags'),prod.get('nombre'),prod.get('ingredients_text', ''))


    feedback = generar_feedback(
        objetivo,
        restr,
        macros,
        apto,
        prod.get('nombre', nombre)
    )

    #  Responder en JSON
    return jsonify({
        'alimento': prod.get('nombre', nombre),
        'cantidad_g': cantidad,
        'macros': macros,
        'apto': apto,
        'motivo': motivo,
        'feedback': feedback,
        'planpremium': bool(planpremium),
        'objetivo': objetivo,
        'usuario': {'peso': peso, 'altura': altura}
    })

# - Premium: métricas y consejos
from datetime import datetime #para mostarle al usuario el plan de comidas del dia que se unio, no cualquier plan, sino un plan personalizado de comida para ese dia

@app.route('/premium/metricas', methods=['GET'])
def metricas():
    usuario = request.args.get('usuario', type=str)
    if not usuario:
        return jsonify({'error': 'usuario requerido'}), 400

    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute('SELECT nombre, objetivo, restricciones, peso, altura, planpremium FROM usuarios WHERE usuario=?', (usuario,))
    row = cur.fetchone()
    con.close()

    if not row:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    nombre, objetivo, restr, peso, altura_cm, plan_db = row
    is_premium = str(plan_db).strip().lower() in ['1', 'true', 'si', 'sí', 'yes', 'y', 's', 'premium']
    if not is_premium:
        return jsonify({'error': 'Funcionalidad Premium. Actualizá tu plan.'}), 403

    if not altura_cm or altura_cm <= 0:
        return jsonify({'error': 'Altura inválida'}), 400

    h = altura_cm / 100.0
    imc = peso / (h * h)

    # Clasificación corporal
    if imc < 18.5:
        cat, consejo = 'Bajo peso', f'{nombre}, estás por debajo del peso saludable. Aumentá calorías y hacé fuerza progresiva.'
    elif imc < 25:
        cat, consejo = 'Saludable', f'{nombre}, estás en un buen rango de salud. Mantené tus hábitos actuales 💪'
    elif imc < 30:
        cat, consejo = 'Sobrepeso', f'{nombre}, estás un poco por encima. Buscá déficit moderado + actividad regular 🏃‍♂️'
    else:
        cat, consejo = 'Obesidad', f'{nombre}, lo mejor es consultar un profesional para un plan guiado 🩺'

    grasa = 10 if imc < 18.5 else 16 if imc < 25 else 22 if imc < 30 else 28
    masa_magra = peso * (1 - grasa / 100)
    fecha_hoy = datetime.now().strftime("%d/%m/%Y")

    objetivo_lower = (objetivo or '').lower()
    restr_lower = (restr or '').lower()

    # Calorías según objetivo
    if 'bajar' in objetivo_lower or 'peso' in objetivo_lower:
        calorias_totales = peso * 25
    elif 'ganar' in objetivo_lower or 'masa' in objetivo_lower:
        calorias_totales = peso * 35
    else:
        calorias_totales = peso * 30

    # PLANES PERSONALIZADOS SEGÚN RESTRICCIÓN + OBJETIVO
    if 'vegano' in restr_lower:
        if 'bajar' in objetivo_lower:
            comidas = {
                "desayuno": ("Smoothie de banana con avena y leche vegetal", 0.25),
                "almuerzo": ("Bowl de quinoa con garbanzos, espinaca y palta", 0.40),
                "cena": ("Salteado de tofu con vegetales y arroz integral", 0.35)
            }
            rest = ("Green Eat", "https://greeneat.com.ar/", "/img/greeneat.png", "Green Eat - comida saludable vegana")
        elif 'ganar' in objetivo_lower:
            comidas = {
                "desayuno": ("Tostadas integrales con mantequilla de maní y licuado de frutilla", 0.25),
                "almuerzo": ("Fideos integrales veganos con lentejas y salsa de tomate natural", 0.40),
                "cena": ("Tofu grillado con batatas al horno", 0.35)
            }
            rest = ("Proteína Fit Fast Food", "https://weareproteina.com", "/img/proteinafit.png", "Proteína Fit - plant based")
        else:  # salud general
            comidas = {
                "desayuno": ("Avena cocida con frutas y semillas de chía", 0.25),
                "almuerzo": ("Wrap integral con hummus y vegetales asados", 0.40),
                "cena": ("Hamburguesa de legumbres con ensalada", 0.35)
            }
            rest = ("Tea Connection", "https://www.teaconnection.com.ar/", "/img/teaconnection.png", "Tea Connection - vegano natural")

    elif 'lact' in restr_lower:
        if 'bajar' in objetivo_lower:
            comidas = {
                "desayuno": ("Té verde con tostadas integrales y palta", 0.25),
                "almuerzo": ("Pollo grillado con arroz y vegetales", 0.40),
                "cena": ("Ensalada de atún con huevo y legumbres", 0.35)
            }
            rest = ("Green Eat", "https://greeneat.com.ar/", "/img/greeneat.png", "Green Eat - sin lactosa")
        elif 'ganar' in objetivo_lower:
            comidas = {
                "desayuno": ("Smoothie de frutilla con proteína en polvo", 0.25),
                "almuerzo": ("Carne magra con papas al horno y vegetales", 0.40),
                "cena": ("Omelette sin lácteos con arroz integral", 0.35)
            }
            rest = ("Proteína Fit Fast Food", "https://weareproteina.com", "/img/proteinafit.png", "Proteína Fit - sin lácteos")
        else:
            comidas = {
                "desayuno": ("Tostadas integrales con mermelada natural", 0.25),
                "almuerzo": ("Wrap de pollo y palta sin queso", 0.40),
                "cena": ("Sopa de verduras y arroz integral", 0.35)
            }
            rest = ("Tea Connection", "https://www.teaconnection.com.ar/", "/img/teaconnection.png", "Tea Connection - sin lácteos")

    elif 'gluten' in restr_lower or 'celiac' in restr_lower:
        if 'bajar' in objetivo_lower:
            comidas = {
                "desayuno": ("Yogur natural con frutas y semillas", 0.25),
                "almuerzo": ("Pollo grillado con quinoa y vegetales", 0.40),
                "cena": ("Sopa de calabaza con pescado al horno", 0.35)
            }
            rest = ("Green Eat", "https://greeneat.com.ar/", "/img/greeneat.png", "Green Eat - sin gluten")
        elif 'ganar' in objetivo_lower:
            comidas = {
                "desayuno": ("Pan sin gluten con mantequilla de maní y licuado de durazno y naranja", 0.25),
                "almuerzo": ("Arroz integral con pollo y vegetales", 0.40),
                "cena": ("Tortilla de papa con ensalada", 0.35)
            }
            rest = ("Proteína Fit Fast Food", "https://weareproteina.com", "/img/proteinafit.png", "Proteína Fit - sin gluten")
        else:
            comidas = {
                "desayuno": ("Avena sin gluten con frutas y semillas", 0.25),
                "almuerzo": ("Salmón con puré de batata", 0.40),
                "cena": ("Ensalada de arroz y vegetales salteados", 0.35)
            }
            rest = ("Tea Connection", "https://www.teaconnection.com.ar/", "/img/teaconnection.png", "Tea Connection - sin gluten")

    else:
        # Plan estándar sin restricciones
        if 'bajar' in objetivo_lower:
            comidas = {
                "desayuno": ("Yogur natural con frutas rojos y avena", 0.25),
                "almuerzo": ("Ensalada de pollo grillado con quinoa y vegetales", 0.40),
                "cena": ("Pescado al horno con puré de calabaza", 0.35)
            }
            rest = ("Green Eat", "https://greeneat.com.ar/", "/img/logo_ggreenEat.jpg", "Green Eat - saludable")
        elif 'ganar' in objetivo_lower:
            comidas = {
                "desayuno": ("Tostadas con mantequilla de maní y batido proteico", 0.25),
                "almuerzo": ("Pasta integral con carne magra y verduras", 0.40),
                "cena": ("Omelette de claras con arroz y pollo", 0.35)
            }
            rest = ("Proteína Fit Fast Food", "https://weareproteina.com", "img/logo_proteinaFitFastFood.jpg", "Proteína Fit - fitness")
        else:
            comidas = {
                "desayuno": ("Tostadas integrales con palta y café con leche", 0.25),
                "almuerzo": ("Wrap de vegetales con hummus y guiso de lentejas", 0.40),
                "cena": ("Salmón grillado con arroz integral y brócoli", 0.35)
            }
            rest = ("Tea Connection", "https://www.teaconnection.com.ar/", "/img/teaconnection.png", "Tea Connection - natural")

    #  Macros por comida (estimados)
    plan_comidas = []
    for tipo, (detalle, porc) in comidas.items():
        kcal = calorias_totales * porc
        prot = kcal * 0.25 / 4
        carb = kcal * 0.50 / 4
        grasa = kcal * 0.25 / 9
        plan_comidas.append({
            "tipo": tipo.capitalize(),
            "detalle": detalle,
            "kcal": round(kcal),
            "prote": round(prot, 1),
            "carbo": round(carb, 1),
            "grasa": round(grasa, 1)
        })

        #  Determinar emoji y título según objetivo + restricción
        icono = "💪"
        subtipo = ""
        if 'vegano' in restr_lower:
            icono = "🥦"
            subtipo = "vegano"
        elif 'lact' in restr_lower:
            icono = "🥛"
            subtipo = "sin lactosa"
        elif 'gluten' in restr_lower or 'celiac' in restr_lower:
            icono = "🌾"
            subtipo = "sin gluten"

        if 'ganar' in objetivo_lower or 'masa' in objetivo_lower:
            tipo_plan = "para ganar masa muscular"
            icono_obj = "💪"
        elif 'bajar' in objetivo_lower or 'peso' in objetivo_lower:
            tipo_plan = "para bajar de peso"
            icono_obj = "🔥"
        else:
            tipo_plan = "para salud general"
            icono_obj = "💚"

        titulo_dia = f"Plan de alimentación {subtipo or 'diario'} {tipo_plan} {icono}{icono_obj}  <br> <br> Día 🠪 {fecha_hoy} "

        # Macros por comida (estimados)
        plan_comidas = []
        for tipo, (detalle, porc) in comidas.items():
            kcal = calorias_totales * porc
            prot = kcal * 0.25 / 4
            carb = kcal * 0.50 / 4
            grasa = kcal * 0.25 / 9
            plan_comidas.append({
                "tipo": tipo.capitalize(),
                "detalle": detalle,
                "kcal": round(kcal),
                "prote": round(prot, 1),
                "carbo": round(carb, 1),
                "grasa": round(grasa, 1)
            })

        plan_dia = {
            "titulo": titulo_dia,
            "comidas": plan_comidas,
            "recomendacion": {
                "texto": "Recomendación de delivery si no te da el tiempo para cocinar:",
                "nombre": rest[0],
                "url": rest[1],
                "img": rest[2],
                "alt": rest[3]
            }
        }

        return jsonify({
            "imc": round(imc, 2),
            "categoria": cat,
            "consejo": consejo,
            "grasa_corporal": round(grasa, 1),
            "masa_magra": round(masa_magra, 1),
            "peso": peso,
            "altura": altura_cm,
            "plan_dia": plan_dia
        })



if __name__ == '__main__':
    app.run(port=5000, debug=True)