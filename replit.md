# Running the project on Replit

This project is a Python 3.12 Streamlit application.

## Run locally or in the Replit Shell

Install the dependencies and start the app:

```bash
python -m pip install -r requirements.txt
OPENAI_API_KEY_PROMPTED=1 streamlit run app0501.py --server.address 0.0.0.0 --server.port 5000 --server.headless true
```

The `OPENAI_API_KEY_PROMPTED` setting prevents a terminal-only prompt in hosted runs. AI features remain disabled unless an API key is configured. The Replit web workflow runs the same command on port 5000.

## Optional service configuration

- AI extraction and image reading need an `OPENAI_API_KEY` environment variable or Streamlit secret.
- Catalog, brand aliases, warehouse rules, and Supabase-backed history need `SUPABASE_URL` and `SUPABASE_KEY` in Replit Secrets. Local Streamlit secrets named `[supabase]` with `url` and `key` entries also work.

The app can start without these settings, but those connected features will be unavailable. Do not commit credentials or customer data. The local product workbooks and order history are excluded from Git; add the required workbooks through an approved private storage method.
