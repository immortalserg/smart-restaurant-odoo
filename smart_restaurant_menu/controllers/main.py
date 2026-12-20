import json
from pathlib import Path

from odoo import http
from odoo.http import request

from ..models.menu import IMAGE_SIZES, is_menu_category, is_menu_product, menu_data, token_ok

BOARD_HTML = Path(__file__).resolve().parents[1] / "static" / "src" / "menu_board.html"
CORS = {"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"}


def _category_ids(value):
    ids = []
    for part in (value or "").split(","):
        part = part.strip()
        if part.isdigit():
            ids.append(int(part))
    return ids


class MenuBoard(http.Controller):
    def _deny(self):
        return request.make_response(
            json.dumps({"error": "invalid or missing token"}),
            headers=[("Content-Type", "application/json"), *CORS.items()],
            status=403,
        )

    @http.route(
        "/smartrestaurant/api/menu",
        type="http",
        auth="public",
        methods=["GET"],
        readonly=True,
        save_session=False,
    )
    def api_menu(self, token=None, lang=None, categories=None, size="512", **_kw):
        if not token_ok(request.env, token):
            return self._deny()
        image_size = int(size) if size.isdigit() and int(size) in IMAGE_SIZES else 512
        data = menu_data(request.env, lang, _category_ids(categories), token, image_size)
        return request.make_response(
            json.dumps(data, ensure_ascii=False),
            headers=[("Content-Type", "application/json; charset=utf-8"), *CORS.items()],
        )

    @http.route(
        "/smartrestaurant/api/image/<int:product_id>/<int:size>",
        type="http",
        auth="public",
        methods=["GET"],
        readonly=True,
        save_session=False,
    )
    def api_image(self, product_id, size, token=None, **_kw):
        if not token_ok(request.env, token):
            return self._deny()
        if size not in IMAGE_SIZES or not is_menu_product(request.env, product_id):
            return request.not_found()
        product = request.env["product.template"].sudo().browse(product_id)
        if not product.image_128:
            return request.not_found()
        return self._image_response(product, f"image_{size}")

    def _image_response(self, record, field):
        stream = request.env["ir.binary"]._get_image_stream_from(record, field)
        stream.max_age = 86400
        response = stream.get_response()
        response.headers["Access-Control-Allow-Origin"] = "*"
        return response

    @http.route(
        "/smartrestaurant/api/category-image/<int:category_id>",
        type="http",
        auth="public",
        methods=["GET"],
        readonly=True,
        save_session=False,
    )
    def api_category_image(self, category_id, token=None, **_kw):
        if not token_ok(request.env, token):
            return self._deny()
        if not is_menu_category(request.env, category_id):
            return request.not_found()
        category = request.env["pos.category"].sudo().browse(category_id)
        if not category.image_128:
            return request.not_found()
        return self._image_response(category, "image_512")

    @http.route(
        "/smartrestaurant/menu-board",
        type="http",
        auth="public",
        methods=["GET"],
        readonly=True,
        save_session=False,
    )
    def menu_board(self, token=None, **_kw):
        if not token_ok(request.env, token):
            return request.make_response(
                "<h1>SmartRestaurant</h1><p>Invalid or missing token.</p>",
                headers=[("Content-Type", "text/html; charset=utf-8")],
                status=403,
            )
        return request.make_response(
            BOARD_HTML.read_text(encoding="utf-8"),
            headers=[
                ("Content-Type", "text/html; charset=utf-8"),
                ("Cache-Control", "no-store"),
                ("Referrer-Policy", "no-referrer"),
            ],
        )
