from flask import Flask, render_template, request, session, redirect, url_for, send_from_directory, flash, send_file, abort
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv
from PIL import Image
import os
from models import db, Usuario, Foto
import uuid
import re
from supabase_client import storage
from io import BytesIO

# Gera a URL publica de uma fotografia armazenada no Supabase
def obter_url_foto(nome_arquivo):
    return storage.get_public_url(nome_arquivo)

# Formatos de imagem que o site aceita
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

# Tamanho maximo que uma imagem pode ter: 5 MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Carrega as informaçoes que estao no arquivo .env
load_dotenv()

# Cria a aplicaçao Flask
app = Flask(__name__)


# Chave usada pelo Flask para proteger a sessao do usuário
app.secret_key = os.getenv("SECRET_KEY")

# ID da conta autorizada a administrar as fotografias
app.config["ADMIN_USER_ID"] = os.getenv("ADMIN_USER_ID")

# Configura a conexao com o banco de dados PostgreSQL
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# Conecta o SQLAlchemy com a aplicaçao Flask
db.init_app(app)


# Pagina inicial
@app.route("/")
def index():

    return render_template("index.html")



# Pagina para visualizar as memorias de um ano ou todas as fotos
@app.route("/fotos/<ano>")
def fotos_por_ano(ano):

    # Inicia a consulta relacionando cada foto ao seu autor
    consulta = db.session.query(
        Foto,
        Usuario.usuario,
        Usuario.id
    ).join(
        Usuario, Foto.usuario_id == Usuario.id
    )

    # Verifica se o usuario deseja visualizar todas as fotos
    if ano == "todos":

        titulo_pagina = "Todas as memórias"

    # Verifica se o usuario escolheu anos desconhecidos
    elif ano == "outros":

        consulta = consulta.filter(Foto.ano.is_(None))
        titulo_pagina = "Memórias de outros anos"

    else:

        # Verifica se o ano informado e valido
        try:
            ano = int(ano)
        except ValueError:
            return "Ano inválido!", 400

        # Busca somente as fotos cadastradas no ano escolhido
        consulta = consulta.filter(Foto.ano == ano)
        titulo_pagina = f"Memórias de {ano}"

    # Busca as fotos junto com o nome de cada autor
    fotos = consulta.order_by(Foto.id.desc()).all()

    # Gera a URL publica de cada fotografia
    fotos_com_url = [
        (foto, usuario, usuario_id, obter_url_foto(foto.imagem))
        for foto, usuario, usuario_id in fotos
    ]

    # Verifica se o usuario logado e administrador
    eh_admin = (
        "usuario_id" in session
        and str(session["usuario_id"]) == app.config["ADMIN_USER_ID"]
    )

    # Mostra as fotos encontradas na pagina
    return render_template(
        "fotos.html",
        fotos=fotos_com_url,
        titulo_pagina=titulo_pagina,
        eh_admin=eh_admin
    )

    


# Pagina para publicar uma nova memoria
@app.route("/publicar", methods=["GET", "POST"])
def publicar():

    # Verifica se o usuario esta logado
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    # Verifica se o usuario e o administrador
    if str(session["usuario_id"]) != app.config["ADMIN_USER_ID"]:
        return render_template("publicacao_indisponivel.html")

    # Verifica se o formulario foi enviado
    if request.method == "POST":

        # Recebe os dados do formulario
        titulo = request.form.get("titulo", "").strip()
        ano = request.form.get("ano")
        descricao = request.form.get("descricao", "").strip()
        foto = request.files.get("foto")

        # Verifica se todos os campos foram preenchidos
        if not titulo or not ano or not descricao or not foto:
            flash("Preencha todos os campos.", "erro")
            return redirect(url_for("publicar"))

        # Verifica o tamanho do titulo
        if len(titulo) > 50:
            flash("O titulo deve ter no maximo 50 caracteres.", "erro")
            return redirect(url_for("publicar"))

        # Verifica o tamanho da descricao
        if len(descricao) > 300:
            flash("A descricao deve ter no maximo 300 caracteres.", "erro")
            return redirect(url_for("publicar"))

        # Verifica o formato da fotografia
        extensao = foto.filename.rsplit(".", 1)[-1].lower()

        if extensao not in {"jpg", "jpeg", "png", "webp"}:
            flash("Formato de imagem nao permitido.", "erro")
            return redirect(url_for("publicar"))


        # Verifica o tamanho da fotografia
        foto.seek(0, 2)
        tamanho_foto = foto.tell()
        foto.seek(0)

        if tamanho_foto == 0:
            flash("Selecione uma fotografia valida.", "erro")
            return redirect(url_for("publicar"))

        if tamanho_foto > MAX_FILE_SIZE:
            flash("A fotografia deve ter no maximo 10 MB.", "erro")
            return redirect(url_for("publicar"))

        # Valida a imagem utilizando o Pillow
        try:
            imagem = Image.open(foto)
            imagem.verify()
            foto.seek(0)
        except Exception:
            flash("O arquivo selecionado nao e uma imagem valida.", "erro")
            return redirect(url_for("publicar"))

        # Converte o ano para o formato utilizado no banco
        if ano == "outros":
            ano = None
        else:
            try:
                ano = int(ano)
            except ValueError:
                flash("Ano selecionado invalido.", "erro")
                return redirect(url_for("publicar"))

        # Gera um nome unico para a fotografia
        nome_seguro = f"{uuid.uuid4()}.{extensao}"

        # Define o tipo de conteudo da imagem
        tipos_imagem = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp"
        }

        try:
            # Envia a fotografia diretamente para o Supabase Storage
            storage.upload(
                nome_seguro,
                foto.read(),
                file_options={
                    "content-type": tipos_imagem[extensao],
                    "upsert": "false"
                }
            )

            # Cria o registro da fotografia no banco de dados
            nova_foto = Foto(
                usuario_id=session["usuario_id"],
                imagem=nome_seguro,
                titulo=titulo,
                ano=ano,
                descricao=descricao
            )

            db.session.add(nova_foto)
            db.session.commit()

        except Exception:
            # Desfaz qualquer alteracao no banco
            db.session.rollback()

            # Remove a imagem do Storage caso tenha sido enviada
            try:
                storage.remove([nome_seguro])
            except Exception:
                pass

            raise

        flash("Memoria publicada com sucesso!", "sucesso")
        return redirect(url_for("fotos_por_ano", ano="todos"))

    return render_template("publicar.html")



# Pagina de login
@app.route("/login", methods=["GET", "POST"])
def login():

    # Verifica se o formulario foi enviado
    if request.method == "POST":

        # Pega os dados do usuario enviados pelo formulario
        nome_usuario = request.form.get("usuario", "").strip()
        senha_usuario = request.form.get("senha")

        # Procura no banco um usuario com esse nome
        usuario = Usuario.query.filter_by(usuario=nome_usuario).first()

        # Verifica se o usuario existe e se a senha esta correta
        if usuario and usuario.verificar_senha(senha_usuario):

            # Guarda o ID do usuario na sessao
            session["usuario_id"] = usuario.id
            flash("Login bem sucedido.", "sucesso")

            return redirect(url_for("index"))

        else:
            flash("Nome de usuário ou senha incorretos.", "erro")

    return render_template("login.html")


# Pagina para criar uma nova conta
@app.route("/criar-conta", methods=["GET", "POST"])
def criar_conta():

    # Verifica se o formulario foi enviado
    if request.method == "POST":

        # Pega os dados enviados pelo formulario
        nome_usuario = request.form.get("usuario", "").strip()
        senha_usuario = request.form.get("senha", "")

        # Verifica se os campos foram preenchidos
        if not nome_usuario or not senha_usuario:
            flash("Preencha todos os campos.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se o nome de usuario e valido
        if len(nome_usuario) > 25:
            flash("O nome de usuário deve ter no máximo 25 caracteres.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se o nome de usuario tem pelo menos 3 caracteres
        if len(nome_usuario) < 3:
            flash("O nome de usuário precisa ter pelo menos 3 caracteres.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se a senha e valida
        if len(senha_usuario) < 8:
            flash("A senha precisa ter pelo menos 8 caracteres.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se a senha tem no máximo 50 caracteres
        if len(senha_usuario) > 50:
            flash("A senha deve ter no máximo 50 caracteres.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se a senha tem pelo menos uma letra e um número
        if not re.search(r"[a-zA-Z]", senha_usuario) or not re.search(r"[0-9]", senha_usuario):
            flash("A senha precisa conter pelo menos uma letra e um número.", "erro")
            return redirect(url_for("criar_conta"))

        # Verifica se o nome de usuario ja esta cadastrado
        usuario_existente = Usuario.query.filter(
            db.func.lower(Usuario.usuario) == nome_usuario.lower()
        ).first()

        if usuario_existente:
            flash("Esse nome de usuário já está em uso.", "erro")
            return redirect(url_for("criar_conta"))

        # Cria um novo usuario
        novo_usuario = Usuario(usuario=nome_usuario)

        # Protege a senha antes de salvar no banco
        novo_usuario.definir_senha_hash(senha_usuario)

        try:
            db.session.add(novo_usuario)
            db.session.commit()

        except IntegrityError:
            db.session.rollback()
            flash("Esse nome de usuário já está em uso.", "erro")
            return redirect(url_for("criar_conta"))

        except Exception:
            db.session.rollback()
            flash("Não foi possível criar sua conta. Tente novamente.", "erro")
            return redirect(url_for("criar_conta"))

        # Ja deixa o usuario logado depois do cadastro
        session["usuario_id"] = novo_usuario.id

        return redirect(url_for("index"))

    return render_template("criar-conta.html")


# Encerra a sessao do usuario
@app.route("/logout")
def logout():

    # Remove o usuario da sessao
    session.pop("usuario_id", None)

    return redirect(url_for("index"))


# Permite baixar uma fotografia armazenada no Supabase
@app.route("/baixar-foto/<int:foto_id>")
def baixar_foto(foto_id):

    # Verifica se o usuario esta logado
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    # Busca somente uma foto pertencente ao usuario logado
    foto = Foto.query.filter_by(
        id=foto_id,
        usuario_id=session["usuario_id"]
    ).first_or_404()

    # Baixa a imagem diretamente do Supabase Storage
    resposta = storage.download(foto.imagem)

    # Envia a imagem como arquivo para download
    return send_file(
        BytesIO(resposta),
        mimetype="application/octet-stream",
        as_attachment=True,
        download_name=foto.imagem
    )


# Pagina onde o usuario poderá ver suas proprias fotos
@app.route("/minha-galeria")
def minha_galeria():
    # Verifica se o usuario está logado
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    # Busca as fotos do usuario no banco de dados
    fotos = Foto.query.filter_by(
        usuario_id=session["usuario_id"]
    ).order_by(Foto.id.desc()).all()

    # Gera a URL publica de cada fotografia no Supabase Storage
    fotos_com_url = [
        (foto, obter_url_foto(foto.imagem))
        for foto in fotos
    ]

    return render_template(
        "minha_galeria.html",
        fotos=fotos_com_url
    )
    



@app.route("/excluir_foto/<int:foto_id>", methods=["POST"])
def excluir_foto(foto_id):

    # Verifica se o usuario esta logado
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    # Busca a fotografia pelo ID
    foto = Foto.query.get_or_404(foto_id)

    # Verifica se o usuario e o administrador
    eh_admin = (
        str(session["usuario_id"]) == app.config["ADMIN_USER_ID"]
    )

    # Verifica se a fotografia pertence ao usuario logado
    eh_dono = foto.usuario_id == session["usuario_id"]

    # Impede a exclusao se nao for administrador nem dono da foto
    if not eh_admin and not eh_dono:
        abort(403)

    try:
        # Remove a imagem do Supabase Storage
        storage.remove([foto.imagem])

        # Remove o registro da fotografia do PostgreSQL
        db.session.delete(foto)
        db.session.commit()

    except Exception:
        db.session.rollback()
        raise

    return redirect(request.referrer or url_for("minha_galeria"))





# Cria as tabelas no banco caso elas ainda nao existam
# with app.app_context():
#     db.create_all()

# # Inicia o servidor Flask
# if __name__ == "__main__":
#     app.run(debug=True)

# Inicia o servidor Flask
if __name__ == "__main__":

    # Cria as tabelas caso ainda nao existam
    with app.app_context():
        db.create_all()

    app.run(host="0.0.0.0", port=5000, debug=True)