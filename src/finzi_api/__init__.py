from finzi_api.environment import load_environment

# Runs before any other module reads os.environ (oidc.py and main.py do so on import)
load_environment()
