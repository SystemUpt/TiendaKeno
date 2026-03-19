from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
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

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# =========================
# RUTAS
# =========================
@app.route("/")
def index():
    return render_template("index.html", usuario=current_user)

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

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)