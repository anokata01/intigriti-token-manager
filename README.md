# Intigriti Token Manager

A lightweight Python CLI tool that handles the full OAuth2 flow for the [Intigriti](https://www.intigriti.com/) external API. It opens your browser for login, catches the callback on a local server, exchanges the authorization code for tokens, and saves them locally. On subsequent runs it automatically refreshes expired tokens — so you always get a valid access token with a single command.

## Features

- **Browser-based login** — opens the Intigriti authorization page automatically.
- **Local callback server** — spins up a temporary HTTP server on `localhost:8913` to capture the OAuth redirect.
- **Token persistence** — saves tokens to `~/.intigriti_tokens.json` with `600` permissions (owner-only).
- **Auto-refresh** — silently refreshes expired tokens using the stored refresh token; falls back to a full login if needed.

## Requirements

- Python 3.10+
- [requests](https://pypi.org/project/requests/)

Install the dependency:

```bash
pip install requests
```

## Setup

1. Clone this repository:

   ```bash
   git clone https://github.com/<your-username>/intigriti-token-manager.git
   cd intigriti-token-manager
   ```

2. Open `intigriti_token_manager.py` and replace the placeholder values at the top of the file with your Intigriti API credentials:

   ```python
   CLIENT_ID = "your-client-id-here"
   CLIENT_SECRET = "your-client-secret-here"
   ```

   You can find these in your Intigriti company dashboard under the External API settings.

## Usage

### Login

Opens your browser to log in to Intigriti. After you authenticate, the callback is captured and tokens are saved automatically.

```bash
python intigriti_token_manager.py login
```

### Get a valid token

Prints a valid access token to stdout. If the saved token is expired it refreshes automatically (or re-triggers a browser login if the refresh token is also expired).

```bash
python intigriti_token_manager.py token
```

This makes it easy to use in scripts:

```bash
curl -H "Authorization: Bearer $(python intigriti_token_manager.py token)" \
     https://api.intigriti.com/external/...
```

### Force refresh

Explicitly refreshes the tokens using the saved refresh token. Falls back to a browser login if no refresh token is available.

```bash
python intigriti_token_manager.py refresh
```

### Help

Run the script with no arguments to see the built-in help:

```bash
python intigriti_token_manager.py
```

## How it works

1. A temporary HTTP server starts on `http://localhost:8913/callback`.
2. Your default browser opens the Intigriti authorization URL.
3. After you log in, Intigriti redirects back to the local server with an authorization code.
4. The script exchanges that code for an access token and refresh token via the Intigriti token endpoint.
5. Tokens are saved to `~/.intigriti_tokens.json` (owner-read/write only).
6. On future runs, the script checks token expiry and refreshes automatically.

## Security notes

- **Never commit your real `CLIENT_SECRET`** to a public repository. Consider using environment variables or a `.env` file for production use.
- Token files are saved with `chmod 600` so only your user account can read them.
- The local callback server binds to `127.0.0.1` only and shuts down immediately after receiving the callback.

## License

MIT
