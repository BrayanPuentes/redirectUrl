from flask import Flask
from web.routes import web_bp

def create_app():
    
    app = Flask(__name__, static_folder=None)
    app.register_blueprint(web_bp)
    #print(app.url_map)
    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=4000, debug=True)
