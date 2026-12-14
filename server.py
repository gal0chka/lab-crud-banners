import argparse
import json
import logging
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import database
from pricing import calculate_final_price, format_price
from validation import MAX_SQLITE_INTEGER, ValidationError, validate_banner


MAX_JSON_SIZE = 32 * 1024
BANNERS_PATH = "/api/banners"
BANNER_ROUTE = re.compile(r"/api/banners/([0-9]{1,19})")
DEFAULT_ORIGINS = ("http://127.0.0.1:5500", "http://localhost:5500")
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


def banner_response(banner: dict) -> dict:
    final_price = calculate_final_price(
        banner["price_kopecks"], banner["discount_percent"]
    )
    return {
        **banner,
        "id_text": str(banner["id"]),
        "final_price_kopecks": final_price,
        "price_text": format_price(banner["price_kopecks"]),
        "final_price_text": format_price(final_price),
    }


def reject_json_constant(value: str) -> None:
    raise ValueError(f"Недопустимая JSON-константа: {value}")


class BannerHandler(BaseHTTPRequestHandler):
    def handle_request(self) -> None:
        path = self.path.partition("?")[0]
        try:
            if path == "/api" or path.startswith("/api/"):
                self.handle_api(path.rstrip("/"))
            else:
                self.serve_client(path)
        except ValidationError as error:
            self.send_error_json(HTTPStatus.BAD_REQUEST, str(error), error.details)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            logging.exception("Request processing failed")
            self.send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR, "Внутренняя ошибка сервера", ["Повторите запрос позже."]
            )

    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = handle_request

    def serve_client(self, path: str) -> None:
        if path in STATIC_FILES:
            if self.command not in ("GET", "HEAD"):
                self.method_not_allowed(("GET", "HEAD"))
                return
            filename, content_type = STATIC_FILES[path]
            body = (database.PROJECT_DIR / "client" / filename).read_bytes()
            self.send_body(HTTPStatus.OK, body, content_type)
        else:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Страница не найдена")

    def handle_api(self, path: str) -> None:
        if path == BANNERS_PATH:
            banner_id = None
            methods = ("GET", "HEAD", "POST", "OPTIONS")
        else:
            match = BANNER_ROUTE.fullmatch(path)
            if match is None:
                self.send_error_json(HTTPStatus.NOT_FOUND, "Маршрут не найден")
                return
            banner_id = int(match.group(1))
            if not 1 <= banner_id <= MAX_SQLITE_INTEGER:
                self.send_error_json(HTTPStatus.NOT_FOUND, "Баннер не найден")
                return
            methods = ("GET", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS")

        method = self.command
        if method not in methods:
            self.method_not_allowed(methods)
        elif method == "OPTIONS":
            allowed = ", ".join(methods)
            self.send_body(HTTPStatus.NO_CONTENT, headers=(
                ("Allow", allowed),
                ("Access-Control-Allow-Methods", allowed),
                ("Access-Control-Allow-Headers", "Content-Type"),
            ), is_api=True)
        elif method == "POST":
            values = validate_banner(self.read_json())
            created_id = database.create_banner(**values)
            banner = banner_response({"id": created_id, **values})
            self.send_json(HTTPStatus.CREATED, banner, (("Location", f"{BANNERS_PATH}/{created_id}"),))
        elif banner_id is None:
            banners = [banner_response(banner) for banner in database.list_banners()]
            self.send_json(HTTPStatus.OK, banners)
        else:
            self.handle_banner(banner_id, method)

    def handle_banner(self, banner_id: int, method: str) -> None:
        if method == "DELETE":
            if database.delete_banner(banner_id):
                self.send_body(HTTPStatus.NO_CONTENT, is_api=True)
            else:
                self.send_error_json(HTTPStatus.NOT_FOUND, "Баннер не найден")
            return

        if method in ("PUT", "PATCH"):
            values = validate_banner(self.read_json(), partial=method == "PATCH")
            banner = database.update_banner(banner_id, values)
        else:
            banner = database.get_banner(banner_id)
        if banner is None:
            self.send_error_json(HTTPStatus.NOT_FOUND, "Баннер не найден")
        else:
            self.send_json(HTTPStatus.OK, banner_response(banner))

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValidationError(["Укажите Content-Type: application/json."])
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,10}", length) or not 0 < int(length) <= MAX_JSON_SIZE:
            raise ValidationError(["Передайте непустое тело запроса размером до 32 КБ."])
        try:
            body = self.rfile.read(int(length)).decode("utf-8")
            return json.loads(body, parse_constant=reject_json_constant)
        except (ValueError, RecursionError):
            raise ValidationError(["Тело запроса содержит некорректный JSON."]) from None

    def method_not_allowed(self, methods: tuple) -> None:
        self.send_error_json(
            HTTPStatus.METHOD_NOT_ALLOWED, "Метод не поддерживается",
            headers=(("Allow", ", ".join(methods)),),
        )

    def send_error_json(self, status: HTTPStatus, message: str, details=(), headers=()) -> None:
        self.send_json(status, {"error": message, "details": list(details)}, headers)

    def send_json(self, status: HTTPStatus, data, headers=()) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8", errors="backslashreplace")
        self.send_body(status, body, "application/json; charset=utf-8", headers, is_api=True)

    def send_body(self, status: HTTPStatus, body=b"", content_type=None, headers=(), *, is_api=False) -> None:
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        if status != HTTPStatus.NO_CONTENT:
            self.send_header("Content-Length", str(len(body)))
        if is_api:
            self.send_header("Cache-Control", "no-store")
            self.send_header("Vary", "Origin")
            origin = self.headers.get("Origin")
            if origin in self.server.cors_origins:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Expose-Headers", "Location")
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Рекламные баннеры с REST API")
    parser.add_argument("--port", type=int, default=8000, help="порт HTTP-сервера")
    parser.add_argument("--db", type=Path, default=database.DATABASE_PATH, help="путь к файлу SQLite")
    parser.add_argument("--cors-origin", action="append", help="разрешённый адрес веб-клиента")
    args = parser.parse_args()

    database.DATABASE_PATH = args.db
    database.initialize_database()
    with ThreadingHTTPServer(("127.0.0.1", args.port), BannerHandler) as server:
        server.cors_origins = set(args.cors_origin or DEFAULT_ORIGINS)
        print(f"Сервер запущен: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
