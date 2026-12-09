import os
import uvicorn
from app import create_app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    reload_enabled = os.environ.get('UVICORN_RELOAD', '0') == '1'
    uvicorn.run(
        'run:app',
        host=os.environ.get('HOST', '127.0.0.1'),
        port=port,
        reload=reload_enabled,
    )
