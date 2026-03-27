
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail
from sqlalchemy import or_, func
import os
import pandas as pd
import requests
import uuid

from config import Config
from functools import wraps
from flask import jsonify
from flask import abort

app = Flask(__name__)
app.config.from_object(Config)

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
mail = Mail(app)

# =========================
# Producto model
# =========================
class Producto(db.Model):
    __tablename__ = "productos"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(255), nullable=False)
    descripcion = db.Column(db.Text)
    clave_prodserv = db.Column(db.String(50))
    linea = db.Column(db.String(150))
    sublinea = db.Column(db.String(150))
    precio = db.Column(db.Numeric(12, 2), default=0.00)
    moneda = db.Column(db.String(10), default="MXN")
    unidad = db.Column(db.String(50))
    existencia = db.Column(db.Numeric(12, 3), default=0.000)
    imagen_url = db.Column(db.Text)
    visible_tienda = db.Column(db.Boolean, default=True)
    sucursal = db.Column(db.String(100), nullable=False, default="CHAVINDA")

    
# =========================
# DIRECCIONES DE USUARIOS
# =========================   
class Direccion(db.Model):
    __tablename__ = "direcciones"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    nombre_recibe = db.Column(db.String(150), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    calle = db.Column(db.String(255), nullable=False)
    numero_exterior = db.Column(db.String(20), nullable=False)
    numero_interior = db.Column(db.String(20))
    colonia = db.Column(db.String(150), nullable=False)
    codigo_postal = db.Column(db.String(10), nullable=False)
    ciudad = db.Column(db.String(100), nullable=False)
    estado = db.Column(db.String(100), nullable=False)
    referencias = db.Column(db.Text)
    es_principal = db.Column(db.Boolean, default=False)
    latitud = db.Column(db.Numeric(10, 7))
    longitud = db.Column(db.Numeric(10, 7))
    altitud = db.Column(db.Numeric(10, 2))

# =========================
# MODELO USER
# =========================
class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100))
    email = db.Column(db.String(150), unique=True, nullable=False)
    telefono = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    direccion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    puntos = db.Column(db.Numeric(12, 2), default=0.00)

# =========================
# CARRITO DE COMPRAS
# =========================
  
class Carrito(db.Model):
    __tablename__ = "carrito"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id", ondelete="CASCADE"), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False, default=1)
    precio_unitario = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    fecha_creacion = db.Column(db.DateTime, server_default=db.func.now())
    fecha_actualizacion = db.Column(db.DateTime, server_default=db.func.now(), onupdate=db.func.now())

    producto = db.relationship("Producto", backref="items_carrito")
    
# =========================
# CONTROL DE PUNTOS DE USUARIOS
# =========================
    
class PuntosMovimiento(db.Model):
    __tablename__ = "puntos_movimientos"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="SET NULL"))
    tipo = db.Column(db.String(20), nullable=False)  # acumulado, canjeado, ajuste
    puntos = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    descripcion = db.Column(db.String(255))
    creado_en = db.Column(db.DateTime, server_default=db.func.now())
 
# =========================
# PEDIDOS REALIZADOS POR LOS USUARIOS
# ========================= 
class Pedido(db.Model):
    __tablename__ = "pedidos"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    folio = db.Column(db.String(50), unique=True, nullable=False)
    total = db.Column(db.Numeric(12, 2), default=0.00)
    estatus = db.Column(db.String(50), default="pendiente")
    metodo_pago = db.Column(db.String(50))
    direccion_envio = db.Column(db.Text)
    direccion_id = db.Column(db.Integer, db.ForeignKey("direcciones.id", ondelete="SET NULL"))

# =========================
# PEDIDOS - DETALLES DE LOS PRODUCTOS QUE CONTIENE CADA PEDIDO
# =========================
class PedidoDetalle(db.Model):
    __tablename__ = "pedido_detalle"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id", ondelete="CASCADE"), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id", ondelete="CASCADE"), nullable=False)
    nombre_producto = db.Column(db.String(255), nullable=False)
    precio_unitario = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    cantidad = db.Column(db.Integer, nullable=False, default=1)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    creado_en = db.Column(db.DateTime, server_default=db.func.now())
    imagen_url = db.Column(db.Text)

    producto = db.relationship("Producto")
    
    
# =========================
# FUNCIONES AUXILIARES
# =========================

def calcular_puntos(total_compra):
    return round((float(total_compra) / 100) * 1.35, 2)

@app.context_processor
def carrito_context():
    total_items_carrito = 0

    if current_user.is_authenticated:
        items = Carrito.query.filter_by(user_id=current_user.id).all()
        total_items_carrito = sum(item.cantidad for item in items)

    return dict(total_items_carrito=total_items_carrito)
    
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))



# =========================
# RUTAS
# =========================
from flask import request

@app.route("/")
def index():
    page = request.args.get("page", 1, type=int)
    sucursal = request.args.get("sucursal", "CHAVINDA").strip().upper()
    busqueda = request.args.get("q", "").strip()

    sucursales = ["CHAVINDA", "PAJACUARAN", "SANTIAGO", "TARECUATO"]

    if sucursal not in sucursales:
        sucursal = "CHAVINDA"

    query = Producto.query.filter_by(
        visible_tienda=True,
        sucursal=sucursal
    )

    if busqueda:
        query = query.filter(
            or_(
                Producto.nombre.ilike(f"%{busqueda}%"),
                Producto.linea.ilike(f"%{busqueda}%"),
                Producto.sublinea.ilike(f"%{busqueda}%")
            )
        )

    productos = query.order_by(Producto.nombre.asc()).paginate(page=page, per_page=20)

    return render_template(
        "index.html",
        productos=productos,
        sucursal_actual=sucursal,
        sucursales=sucursales,
        busqueda=busqueda
    )

# =========================
# verificar si el usuario es admin
# =========================
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("login"))
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@app.route("/admin/usuarios")
@login_required
@admin_required
def admin_usuarios():
    usuarios = User.query.order_by(User.id.desc()).all()
    return render_template("admin_usuarios.html", usuarios=usuarios)
# =========================

@app.route("/check-email", methods=["POST"])
def check_email():
    email = request.form.get("email", "").strip().lower()

    if not email:
        return jsonify({"exists": False, "message": ""})

    usuario = User.query.filter_by(email=email).first()

    if usuario:
        return jsonify({
            "exists": True,
            "message": "Este correo ya está en uso."
        })

    return jsonify({
        "exists": False,
        "message": "Correo disponible."
    })



@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nombre = request.form.get("nombre")
        apellidos = request.form.get("apellidos")
        email = request.form.get("email")
        telefono = request.form.get("telefono")
        password = request.form.get("password")
        direccion = request.form.get("direccion")

        if not nombre or not email or not password:
            flash("Nombre, correo y contraseña son obligatorios.", "danger")
            return redirect(url_for("register"))

        # quitar espacios
        email = email.strip().lower()

        # verificar si ya existe
        usuario_existente = User.query.filter_by(email=email).first()
        if usuario_existente:
            flash("Ese correo ya está en uso. Intenta con otro.", "warning")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        nuevo_usuario = User(
            nombre=nombre,
            apellidos=apellidos,
            email=email,
            telefono=telefono,
            password_hash=password_hash,
            direccion=direccion
        )
        telefono = request.form.get("telefono", "").strip()

        if not telefono.isdigit() or len(telefono) != 10:
            flash("El teléfono debe tener exactamente 10 dígitos.", "danger")
            return render_template("register.html",
                nombre=nombre,
                apellidos=apellidos,
                email=email,
                telefono=telefono,
                direccion=direccion
    )

        try:
            db.session.add(nuevo_usuario)
            db.session.commit()
            flash("Usuario registrado correctamente. Ahora inicia sesión.", "success")
            return redirect(url_for("login"))
        except Exception:
            db.session.rollback()
            flash("Error al registrar usuario.", "danger")
            return render_template("register.html",
                nombre=nombre,
                apellidos=apellidos,
                email=email,
                telefono=telefono,
                direccion=direccion
            )

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        usuario = User.query.filter_by(email=email).first()

        if usuario and check_password_hash(usuario.password_hash, password):
            login_user(usuario)
            flash("Inicio de sesión correcto.", "success")
            return redirect(url_for("index"))
        else:
            flash("Correo o contraseña incorrectos.", "danger")
            return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", usuario=current_user)

# =========================
# IMPORTAR PRODUCTOS DESDE EXCEL
# =========================
@app.route("/importar-productos", methods=["GET", "POST"])
@login_required
def importar_productos():
    if not current_user.is_admin:
        abort(403)

    if request.method == "POST":
        archivo = request.files.get("archivo_excel")
        sucursal = request.form.get("sucursal", "").upper()

        if not archivo:
            flash("Selecciona un archivo", "danger")
            return redirect(url_for("importar_productos"))

        try:
            df = pd.read_excel(archivo)

            for _, row in df.iterrows():
                codigo = str(row.get("Código", "")).strip()
                nombre = str(row.get("Descripción", "")).strip()
                unidad = str(row.get("Medida", "")).strip()
                linea = str(row.get("Línea", "")).strip()
                sublinea = str(row.get("Sublínea", "")).strip()
                imagen = str(row.get("Imagen(URL)", "")).strip()

                precio_val = row.get("Precio de venta", 0)
                precio = float(precio_val) if pd.notna(precio_val) else 0

                if not codigo or not nombre:
                    continue

                producto = Producto.query.filter_by(
                    codigo=codigo,
                    sucursal=sucursal
                ).first()

                if producto:
                    producto.nombre = nombre
                    producto.precio = precio
                    producto.linea = linea
                    producto.sublinea = sublinea
                    producto.unidad = unidad
                    producto.imagen_url = imagen
                else:
                    nuevo = Producto(
                        codigo=codigo,
                        nombre=nombre,
                        precio=precio,
                        linea=linea,
                        sublinea=sublinea,
                        unidad=unidad,
                        imagen_url=imagen,
                        sucursal=sucursal
                    )
                    db.session.add(nuevo)

            db.session.commit()
            flash("Productos importados correctamente", "success")
            return redirect(url_for("index", sucursal=sucursal))

        except Exception as e:
            db.session.rollback()
            flash(f"Error: {str(e)}", "danger")

    return render_template("importar_productos.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("login"))


# =========================
# PERFIL DE USUARIO - ACTUALIZAR DATOS Y AGREGAR DIRECCIONES
# =========================
@app.route("/mi-perfil", methods=["GET", "POST"])
@login_required
def mi_perfil():
    if request.method == "POST":
        accion = request.form.get("accion")

        if accion == "actualizar_perfil":
            nombre = request.form.get("nombre", "").strip()
            apellidos = request.form.get("apellidos", "").strip()
            email = request.form.get("email", "").strip().lower()
            telefono = request.form.get("telefono", "").strip()

            if not nombre or not email:
                flash("Nombre y correo son obligatorios.", "danger")
                return redirect(url_for("mi_perfil"))

            if not telefono.isdigit() or len(telefono) != 10:
                flash("El teléfono debe tener exactamente 10 dígitos numéricos.", "danger")
                return redirect(url_for("mi_perfil"))

            usuario_existente = User.query.filter(
                User.email == email,
                User.id != current_user.id
            ).first()

            if usuario_existente:
                flash("Ese correo ya está en uso por otro usuario.", "warning")
                return redirect(url_for("mi_perfil"))

            current_user.nombre = nombre
            current_user.apellidos = apellidos
            current_user.email = email
            current_user.telefono = telefono

            db.session.commit()
            flash("Datos personales actualizados correctamente.", "success")
            return redirect(url_for("mi_perfil"))

        elif accion == "agregar_direccion":
            nombre_recibe = request.form.get("nombre_recibe", "").strip()
            telefono_dir = request.form.get("telefono_direccion", "").strip()
            calle = request.form.get("calle", "").strip()
            numero_exterior = request.form.get("numero_exterior", "").strip()
            numero_interior = request.form.get("numero_interior", "").strip()
            colonia = request.form.get("colonia", "").strip()
            codigo_postal = request.form.get("codigo_postal", "").strip()
            ciudad = request.form.get("ciudad", "").strip()
            estado = request.form.get("estado", "").strip()
            referencias = request.form.get("referencias", "").strip()
            es_principal = request.form.get("es_principal") == "1"
            latitud = request.form.get("latitud", "").strip()
            longitud = request.form.get("longitud", "").strip()
            altitud = request.form.get("altitud", "").strip()

            if not all([nombre_recibe, telefono_dir, calle, numero_exterior, colonia, codigo_postal, ciudad, estado]):
                flash("Completa todos los campos obligatorios de la dirección.", "danger")
                return redirect(url_for("mi_perfil"))

            if not telefono_dir.isdigit() or len(telefono_dir) != 10:
                flash("El teléfono de la dirección debe tener exactamente 10 dígitos.", "danger")
                return redirect(url_for("mi_perfil"))

            if es_principal:
                Direccion.query.filter_by(user_id=current_user.id, es_principal=True).update({"es_principal": False})

            nueva_direccion = Direccion(
                user_id=current_user.id,
                nombre_recibe=nombre_recibe,
                telefono=telefono_dir,
                calle=calle,
                numero_exterior=numero_exterior,
                numero_interior=numero_interior or None,
                colonia=colonia,
                codigo_postal=codigo_postal,
                ciudad=ciudad,
                estado=estado,
                referencias=referencias or None,
                es_principal=es_principal,
                latitud=float(latitud) if latitud else None,
                longitud=float(longitud) if longitud else None,
                altitud=float(altitud) if altitud else None
            )

            db.session.add(nueva_direccion)
            db.session.commit()
            flash("Dirección agregada correctamente.", "success")
            return redirect(url_for("mi_perfil"))

        elif accion == "actualizar_direccion":
            direccion_id = request.form.get("direccion_id", "").strip()
            direccion = Direccion.query.filter_by(id=direccion_id, user_id=current_user.id).first()

            if not direccion:
                flash("Dirección no encontrada.", "danger")
                return redirect(url_for("mi_perfil"))

            nombre_recibe = request.form.get("nombre_recibe", "").strip()
            telefono_dir = request.form.get("telefono_direccion", "").strip()
            calle = request.form.get("calle", "").strip()
            numero_exterior = request.form.get("numero_exterior", "").strip()
            numero_interior = request.form.get("numero_interior", "").strip()
            colonia = request.form.get("colonia", "").strip()
            codigo_postal = request.form.get("codigo_postal", "").strip()
            ciudad = request.form.get("ciudad", "").strip()
            estado = request.form.get("estado", "").strip()
            referencias = request.form.get("referencias", "").strip()
            es_principal = request.form.get("es_principal") == "1"
            latitud = request.form.get("latitud", "").strip()
            longitud = request.form.get("longitud", "").strip()
            altitud = request.form.get("altitud", "").strip()

            if not all([nombre_recibe, telefono_dir, calle, numero_exterior, colonia, codigo_postal, ciudad, estado]):
                flash("Completa todos los campos obligatorios de la dirección.", "danger")
                return redirect(url_for("mi_perfil"))

            if not telefono_dir.isdigit() or len(telefono_dir) != 10:
                flash("El teléfono de la dirección debe tener exactamente 10 dígitos.", "danger")
                return redirect(url_for("mi_perfil"))

            if es_principal:
                Direccion.query.filter(
                    Direccion.user_id == current_user.id,
                    Direccion.id != direccion.id,
                    Direccion.es_principal == True
                ).update({"es_principal": False})

            direccion.nombre_recibe = nombre_recibe
            direccion.telefono = telefono_dir
            direccion.calle = calle
            direccion.numero_exterior = numero_exterior
            direccion.numero_interior = numero_interior or None
            direccion.colonia = colonia
            direccion.codigo_postal = codigo_postal
            direccion.ciudad = ciudad
            direccion.estado = estado
            direccion.referencias = referencias or None
            direccion.es_principal = es_principal
            direccion.latitud = float(latitud) if latitud else None
            direccion.longitud = float(longitud) if longitud else None
            direccion.altitud = float(altitud) if altitud else None

            db.session.commit()
            flash("Dirección actualizada correctamente.", "success")
            return redirect(url_for("mi_perfil"))

    direcciones = Direccion.query.filter_by(user_id=current_user.id)\
        .order_by(Direccion.es_principal.desc(), Direccion.id.desc()).all()

    return render_template("mi_perfil.html", direcciones=direcciones)

# =========================
# ELIMINAR DIRECCIÓN
# =========================
@app.route("/eliminar-direccion/<int:direccion_id>", methods=["POST"])
@login_required
def eliminar_direccion(direccion_id):
    direccion = Direccion.query.filter_by(id=direccion_id, user_id=current_user.id).first()

    if not direccion:
        flash("Dirección no encontrada.", "danger")
        return redirect(url_for("mi_perfil"))

    try:
        db.session.delete(direccion)
        db.session.commit()
        flash("Dirección eliminada correctamente.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Error al eliminar dirección: {str(e)}", "danger")

    return redirect(url_for("mi_perfil"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    direcciones = Direccion.query.filter_by(user_id=current_user.id) \
        .order_by(Direccion.es_principal.desc(), Direccion.id.desc()).all()

    items_carrito = Carrito.query.filter_by(user_id=current_user.id).all()

    if not items_carrito:
        flash("Tu carrito está vacío.", "warning")
        return redirect(url_for("ver_carrito"))

    total_pedido = sum(float(item.subtotal) for item in items_carrito)

    if request.method == "POST":
        direccion_id = request.form.get("direccion_id", "").strip()
        canjear_puntos = request.form.get("canjear_puntos", "").strip()

        if not direccion_id:
            flash("Selecciona una dirección para continuar.", "danger")
            return render_template(
                "checkout.html",
                direcciones=direcciones,
                total_pedido=total_pedido
            )

        direccion = Direccion.query.filter_by(
            id=direccion_id,
            user_id=current_user.id
        ).first()

        if not direccion:
            flash("La dirección seleccionada no es válida.", "danger")
            return render_template(
                "checkout.html",
                direcciones=direcciones,
                total_pedido=total_pedido
            )

        puntos_disponibles = float(current_user.puntos or 0)

        if canjear_puntos == "":
            puntos_a_usar = 0.0
        else:
            try:
                puntos_a_usar = float(canjear_puntos)
            except ValueError:
                puntos_a_usar = 0.0

        if puntos_a_usar < 0:
            puntos_a_usar = 0.0

        if puntos_a_usar > puntos_disponibles:
            puntos_a_usar = puntos_disponibles

        if puntos_a_usar > total_pedido:
            puntos_a_usar = total_pedido

        total_final = total_pedido - puntos_a_usar

        import uuid
        folio_generado = f"PED-{str(uuid.uuid4())[:8].upper()}"

        nuevo_pedido = Pedido(
            user_id=current_user.id,
            folio=folio_generado,
            total=total_final,
            estatus="pagado",
            metodo_pago="prueba",
            direccion_id=direccion.id,
            direccion_envio=f"{direccion.calle} #{direccion.numero_exterior}, {direccion.colonia}, {direccion.ciudad}, {direccion.estado}, CP {direccion.codigo_postal}"
        )

        db.session.add(nuevo_pedido)
        db.session.flush()

        # guardar detalle real del pedido
        for item in items_carrito:
            detalle = PedidoDetalle(
                pedido_id=nuevo_pedido.id,
                producto_id=item.producto_id,
                nombre_producto=item.producto.nombre,
                precio_unitario=item.precio_unitario,
                cantidad=item.cantidad,
                subtotal=item.subtotal,
                imagen_url=item.producto.imagen_url
            )
            db.session.add(detalle)

        # descontar puntos solo si el cliente quiere
        if puntos_a_usar > 0:
            current_user.puntos = puntos_disponibles - puntos_a_usar
        else:
            current_user.puntos = puntos_disponibles

        # acumular puntos por el total final pagado
        puntos_ganados = calcular_puntos(total_final)
        current_user.puntos = float(current_user.puntos or 0) + puntos_ganados

        movimiento_acumulado = PuntosMovimiento(
            user_id=current_user.id,
            pedido_id=nuevo_pedido.id,
            tipo="acumulado",
            puntos=puntos_ganados,
            descripcion=f"Puntos generados por pedido {folio_generado}"
        )
        db.session.add(movimiento_acumulado)

        # vaciar carrito después de compra real
        for item in items_carrito:
            db.session.delete(item)

        db.session.commit()
        db.session.refresh(current_user)

        if puntos_a_usar > 0:
            flash(
                f"Compra realizada correctamente. Usaste {puntos_a_usar:.2f} puntos y ganaste {puntos_ganados:.2f} nuevos puntos.",
                "success"
            )
        else:
            flash(
                f"Compra realizada correctamente. Ganaste {puntos_ganados:.2f} puntos.",
                "success"
            )

        return redirect(url_for("mis_pedidos"))

    return render_template(
        "checkout.html",
        direcciones=direcciones,
        total_pedido=total_pedido
    )
# =========================
# CARRITO - AGREGAR PRODUCTOS AL CARRITO
# =========================
from flask import jsonify

@app.route("/agregar-carrito/<int:producto_id>", methods=["POST"])
@login_required
def agregar_carrito(producto_id):
    producto = Producto.query.filter_by(id=producto_id, visible_tienda=True).first()

    if not producto:
        return jsonify({
            "ok": False,
            "message": "Producto no encontrado."
        }), 404

    item = Carrito.query.filter_by(
        user_id=current_user.id,
        producto_id=producto_id
    ).first()

    precio = float(producto.precio)

    if item:
        item.cantidad += 1
        item.precio_unitario = precio
        item.subtotal = item.cantidad * precio
    else:
        item = Carrito(
            user_id=current_user.id,
            producto_id=producto_id,
            cantidad=1,
            precio_unitario=precio,
            subtotal=precio
        )
        db.session.add(item)

    db.session.commit()

    total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

    return jsonify({
        "ok": True,
        "message": f"Se agregó {producto.nombre} al carrito.",
        "total_items_carrito": total_items_carrito
    })
# =========================
# CARRITO - VER CONTENIDO DEL CARRITO
# =========================
@app.route("/carrito")
@login_required
def ver_carrito():
    items = Carrito.query.filter_by(user_id=current_user.id).all()
    total = sum(float(item.subtotal) for item in items)

    return render_template("carrito.html", items=items, total=total)


# =========================
# CARRITO - SUMAR CANTIDAD DE UN PRODUCTO EN EL CARRITO
# =========================
@app.route("/carrito/sumar/<int:item_id>", methods=["POST"])
@login_required
def sumar_carrito(item_id):
    item = Carrito.query.filter_by(id=item_id, user_id=current_user.id).first()

    if not item:
        return jsonify({
            "ok": False,
            "message": "Producto no encontrado en el carrito."
        }), 404

    item.cantidad += 1
    item.subtotal = float(item.precio_unitario) * item.cantidad

    db.session.commit()

    total = sum(float(i.subtotal) for i in Carrito.query.filter_by(user_id=current_user.id).all())
    total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

    return jsonify({
        "ok": True,
        "item_id": item.id,
        "cantidad": item.cantidad,
        "subtotal": float(item.subtotal),
        "total": float(total),
        "total_items_carrito": total_items_carrito
    })
# =========================
# CARRITO - RESTAR CANTIDAD DE UN PRODUCTO EN EL CARRITO O ELIMINAR SI LLEGA A CERO
# =========================
@app.route("/carrito/restar/<int:item_id>", methods=["POST"])
@login_required
def restar_carrito(item_id):
    item = Carrito.query.filter_by(id=item_id, user_id=current_user.id).first()

    if not item:
        return jsonify({
            "ok": False,
            "message": "Producto no encontrado en el carrito."
        }), 404

    eliminado = False

    if item.cantidad > 1:
        item.cantidad -= 1
        item.subtotal = float(item.precio_unitario) * item.cantidad
    else:
        db.session.delete(item)
        eliminado = True

    db.session.commit()

    total = sum(float(i.subtotal) for i in Carrito.query.filter_by(user_id=current_user.id).all())
    total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

    return jsonify({
        "ok": True,
        "item_id": item_id,
        "eliminado": eliminado,
        "cantidad": 0 if eliminado else item.cantidad,
        "subtotal": 0 if eliminado else float(item.subtotal),
        "total": float(total),
        "total_items_carrito": total_items_carrito
    })
# =========================
# CARRITO - ELIMINAR UN PRODUCTO DEL CARRITO
# =========================
@app.route("/carrito/eliminar/<int:item_id>", methods=["POST"])
@login_required
def eliminar_item_carrito(item_id):
    item = Carrito.query.filter_by(id=item_id, user_id=current_user.id).first()

    if not item:
        return jsonify({
            "ok": False,
            "message": "Producto no encontrado en el carrito."
        }), 404

    db.session.delete(item)
    db.session.commit()

    total = sum(float(i.subtotal) for i in Carrito.query.filter_by(user_id=current_user.id).all())
    total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

    return jsonify({
        "ok": True,
        "item_id": item_id,
        "total": float(total),
        "total_items_carrito": total_items_carrito
    })
    
    
# =========================
# CARRITO - ACTUALIZAR CANTIDAD DE UN PRODUCTO EN EL CARRITO (AJUSTE DIRECTO)
# ========================
@app.route("/carrito/actualizar-cantidad/<int:item_id>", methods=["POST"])
@login_required
def actualizar_cantidad_carrito(item_id):
    item = Carrito.query.filter_by(id=item_id, user_id=current_user.id).first()

    if not item:
        return jsonify({
            "ok": False,
            "message": "Producto no encontrado en el carrito."
        }), 404

    data = request.get_json(silent=True) or {}
    cantidad = data.get("cantidad")

    try:
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        return jsonify({
            "ok": False,
            "message": "Cantidad inválida."
        }), 400

    if cantidad < 1:
        db.session.delete(item)
        db.session.commit()

        total = sum(float(i.subtotal) for i in Carrito.query.filter_by(user_id=current_user.id).all())
        total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

        return jsonify({
            "ok": True,
            "item_id": item_id,
            "eliminado": True,
            "total": float(total),
            "total_items_carrito": total_items_carrito
        })

    item.cantidad = cantidad
    item.subtotal = float(item.precio_unitario) * item.cantidad
    db.session.commit()

    total = sum(float(i.subtotal) for i in Carrito.query.filter_by(user_id=current_user.id).all())
    total_items_carrito = sum(i.cantidad for i in Carrito.query.filter_by(user_id=current_user.id).all())

    return jsonify({
        "ok": True,
        "item_id": item.id,
        "eliminado": False,
        "cantidad": item.cantidad,
        "subtotal": float(item.subtotal),
        "total": float(total),
        "total_items_carrito": total_items_carrito
    })

# =========================
# MIS PEDIDOS - VER HISTORIAL DE PEDIDOS REALIZADOS POR EL USUARIO
# =========================
@app.route("/mis-pedidos")
@login_required
def mis_pedidos():
    pedidos = Pedido.query.filter_by(user_id=current_user.id) \
        .order_by(Pedido.id.desc()).all()

    return render_template("mis_pedidos.html", pedidos=pedidos)


# =========================
# MIS PEDIDOS - VER DETALLE DE UN PEDIDO ESPECÍFICO REALIZADO POR EL USUARIO
# =========================
@app.route("/mis-pedidos/<int:pedido_id>")
@login_required
def detalle_pedido(pedido_id):
    pedido = Pedido.query.filter_by(id=pedido_id, user_id=current_user.id).first_or_404()

    detalles = PedidoDetalle.query.filter_by(pedido_id=pedido.id).all()

    return render_template("detalle_pedido.html", pedido=pedido, detalles=detalles)

# =========================
# UBICACIÓN POR COORDENADAS
# =========================
@app.route("/reverse-geocode", methods=["POST"])
@login_required
def reverse_geocode():
    try:
        data = request.get_json(silent=True) or {}
        lat = data.get("lat")
        lon = data.get("lon")

        if lat is None or lon is None:
            return jsonify({"ok": False, "message": "Faltan coordenadas"}), 400

        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            "lat": lat,
            "lon": lon,
            "format": "jsonv2",
            "addressdetails": 1,
            "zoom": 18,
            "email": "tu_correo@dominio.com"  # cámbialo por uno real
        }
        headers = {
            "User-Agent": "SuperKenoTienda/1.0 (contacto: tu_correo@dominio.com)"
        }

        r = requests.get(url, params=params, headers=headers, timeout=15)
        r.raise_for_status()
        data = r.json()

        address = data.get("address", {})

        calle = (
            address.get("road")
            or address.get("pedestrian")
            or address.get("residential")
            or address.get("footway")
            or ""
        )

        numero_exterior = (
            address.get("house_number")
            or ""
        )

        colonia = (
            address.get("suburb")
            or address.get("neighbourhood")
            or address.get("quarter")
            or address.get("city_district")
            or ""
        )

        codigo_postal = address.get("postcode", "") or ""
        ciudad = (
            address.get("city")
            or address.get("town")
            or address.get("village")
            or address.get("municipality")
            or ""
        )
        estado = address.get("state", "") or ""

        return jsonify({
            "ok": True,
            "display_name": data.get("display_name", ""),
            "direccion": {
                "calle": calle,
                "numero_exterior": numero_exterior,
                "numero_interior": "",
                "colonia": colonia,
                "codigo_postal": codigo_postal,
                "ciudad": ciudad,
                "estado": estado
            }
        })

    except requests.RequestException:
        return jsonify({"ok": False, "message": "No se pudo consultar Nominatim"}), 502
    except Exception as e:
        return jsonify({"ok": False, "message": str(e)}), 500
    
    
# =========================
# PUNTOS DE USUARIOS - HISTORIAL DE MOVIMIENTOS
# =========================
@app.route("/mis-puntos")
@login_required
def mis_puntos():
    movimientos = PuntosMovimiento.query.filter_by(
        user_id=current_user.id,
        tipo="acumulado"
    ).order_by(PuntosMovimiento.id.desc()).all()

    usuario = User.query.get(current_user.id)

    total_acumulado = db.session.query(
        func.coalesce(func.sum(PuntosMovimiento.puntos), 0)
    ).filter(
        PuntosMovimiento.user_id == current_user.id,
        PuntosMovimiento.tipo == "acumulado"
    ).scalar()

    return render_template(
        "mis_puntos.html",
        movimientos=movimientos,
        usuario=usuario,
        total_acumulado=float(total_acumulado or 0)
    )
# =========================
# PROBAR CÁLCULO DE PUNTOS
# =========================
@app.route("/sumar-puntos-prueba")
@login_required
def sumar_puntos_prueba():
    total_pedido = 350.00
    puntos_ganados = calcular_puntos(total_pedido)

    current_user.puntos = float(current_user.puntos or 0) + puntos_ganados

    movimiento = PuntosMovimiento(
        user_id=current_user.id,
        tipo="acumulado",
        puntos=puntos_ganados,
        descripcion="Prueba manual de puntos"
    )

    db.session.add(movimiento)
    db.session.commit()
    db.session.refresh(current_user)

    return f"Se agregaron {puntos_ganados} puntos. Nuevo saldo: {float(current_user.puntos):.2f}"

@app.route("/compra-prueba")
@login_required
def compra_prueba():
    total_pedido = 350.00
    usar_puntos = False

    puntos_disponibles = float(current_user.puntos or 0)
    descuento_puntos = 0.0

    if usar_puntos:
        descuento_puntos = min(puntos_disponibles, total_pedido)

    total_final = total_pedido - descuento_puntos

    folio_generado = f"TEST-{str(uuid.uuid4())[:8].upper()}"

    nuevo_pedido = Pedido(
        user_id=current_user.id,
        folio=folio_generado,
        total=total_final,
        estatus="pagado",
        metodo_pago="prueba",
        direccion_envio="Compra de prueba"
    )

    db.session.add(nuevo_pedido)
    db.session.flush()

    if descuento_puntos > 0:
        current_user.puntos = puntos_disponibles - descuento_puntos

        movimiento_canje = PuntosMovimiento(
            user_id=current_user.id,
            pedido_id=nuevo_pedido.id,
            tipo="canjeado",
            puntos=descuento_puntos,
            descripcion=f"Puntos usados en pedido de prueba {folio_generado}"
        )
        db.session.add(movimiento_canje)

    puntos_ganados = calcular_puntos(total_final)
    current_user.puntos = float(current_user.puntos or 0) + puntos_ganados

    movimiento_acumulado = PuntosMovimiento(
        user_id=current_user.id,
        pedido_id=nuevo_pedido.id,
        tipo="acumulado",
        puntos=puntos_ganados,
        descripcion=f"Puntos generados por pedido de prueba {folio_generado}"
    )
    db.session.add(movimiento_acumulado)

    db.session.commit()
    db.session.refresh(current_user)

    return f"""
    Compra de prueba realizada.<br>
    Total original: ${total_pedido:.2f}<br>
    Puntos usados: {descuento_puntos:.2f}<br>
    Total final: ${total_final:.2f}<br>
    Puntos ganados: {puntos_ganados:.2f}<br>
    Nuevo saldo: {float(current_user.puntos):.2f}<br>
    Folio: {folio_generado}
    """


if __name__ == "__main__":
    app.run(debug=True)
    
    