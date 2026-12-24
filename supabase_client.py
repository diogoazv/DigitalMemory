import os
from dotenv import load_dotenv
from supabase import create_client

# Carrega as variaveis do arquivo .env
load_dotenv()

# Credenciais do Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Verifica se as credenciais foram configuradas
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Credenciais do Supabase nao encontradas no .env")

# Cria a conexao com o Supabase
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Acessa o bucket de fotografias
storage = supabase.storage.from_("fotos")
