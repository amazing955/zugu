from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


@database_sync_to_async
def authenticate_token(token):
    try:
        authentication = JWTAuthentication()
        validated_token = authentication.get_validated_token(token)
        return authentication.get_user(validated_token)
    except (InvalidToken, TokenError, AuthenticationFailed):
        return None


class JWTAuthMiddleware:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'websocket':
            return await self.inner(scope, receive, send)

        query = parse_qs(scope.get('query_string', b'').decode('ascii', errors='ignore'))
        token = (query.get('token') or [None])[0]

        if token is None:
            for name, value in scope.get('headers', []):
                if name.lower() == b'authorization':
                    try:
                        authorization = value.decode('ascii')
                    except UnicodeDecodeError:
                        authorization = ''
                    prefix, _, candidate = authorization.partition(' ')
                    if prefix.lower() == 'bearer':
                        token = candidate
                    break

        scope['user'] = await authenticate_token(token) if token else None
        return await self.inner(scope, receive, send)
