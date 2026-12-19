from odoo import fields, models

from .photo_folder import DEFAULT_FOLDER, FOLDER_PARAM


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sr_photo_folder = fields.Char(
        "Photo folder", default=DEFAULT_FOLDER, config_parameter=FOLDER_PARAM
    )
    sr_photo_auto_sync = fields.Boolean("Sync automatically")
    sr_photo_sync_interval = fields.Integer("Every (minutes)", default=10)

    def _sr_photo_cron(self):
        return self.env.ref("smart_restaurant_catalog.ir_cron_sr_photo_sync").sudo()

    def get_values(self):
        values = super().get_values()
        cron = self._sr_photo_cron()
        values.update(
            sr_photo_auto_sync=cron.active,
            sr_photo_sync_interval=cron.interval_number if cron.interval_type == "minutes" else 10,
        )
        return values

    def set_values(self):
        result = super().set_values()
        cron = self._sr_photo_cron()
        interval = max(1, self.sr_photo_sync_interval or 10)
        if (cron.active, cron.interval_number, cron.interval_type) != (
            self.sr_photo_auto_sync,
            interval,
            "minutes",
        ):
            cron.write(
                {
                    "active": self.sr_photo_auto_sync,
                    "interval_number": interval,
                    "interval_type": "minutes",
                }
            )
        return result

    def action_sr_photo_sync(self):
        self.ensure_one()
        self.execute()
        return self.env["sr.photo.file"].action_sync_now()

    def action_sr_photo_files(self):
        self.ensure_one()
        self.execute()
        return self.env["ir.actions.actions"]._for_xml_id(
            "smart_restaurant_catalog.action_sr_photo_file"
        )
