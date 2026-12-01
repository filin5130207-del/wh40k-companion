import json

from odoo import fields, models
from odoo.exceptions import AccessError, UserError


class Wh40kUnit(models.Model):
    _name = "wh40k.unit"
    _description = "WH40k Unit"
    _order = "id"

    name = fields.Char(required=True)
    detachment_id = fields.Many2one(
        "wh40k.detachment",
        required=True,
        ondelete="cascade",
        index=True,
    )
    quantity = fields.Integer(default=1)
    points = fields.Integer(default=0)
    keywords = fields.Char()
    model_ids = fields.One2many("wh40k.model", "unit_id", string="Models")
    ability_ids = fields.One2many("wh40k.ability", "unit_id", string="Abilities")
    model_name_overrides = fields.Text(default="{}", string="Model Name Overrides")
    extra_text = fields.Text(string="Additional Text")
    # Imported defaults; live match tracking lives on wh40k.match.unit.line.
    current_models = fields.Integer(string="Models Remaining")
    current_wounds = fields.Integer(string="Wounds Remaining")

    def _roster_owner_partner(self):
        self.ensure_one()
        return self.detachment_id.force_id.roster_id.partner_id

    def _require_owner(self, partner):
        self.ensure_one()
        owner = self._roster_owner_partner()
        if not partner or not owner or owner.id != partner.id:
            raise AccessError("Only the roster owner can change it.")
        return True

    def _model_name_override_map(self):
        self.ensure_one()
        try:
            data = json.loads(self.model_name_overrides or "{}")
        except json.JSONDecodeError:
            data = {}
        return data if isinstance(data, dict) else {}

    def _model_row_seed(self):
        self.ensure_one()
        overrides = self._model_name_override_map()
        rows = []
        for model in self.model_ids:
            qty = max(1, int(model.quantity or 1))
            try:
                wounds = max(1, int(model.wounds or 1))
            except (TypeError, ValueError):
                wounds = 1
            base_name = model.name or self.name or "Model"
            for index in range(qty):
                key = f"{model.id}:{index}"
                rows.append(
                    {
                        "key": key,
                        "model_id": model.id,
                        "index": index,
                        "name": overrides.get(key) or (base_name if qty == 1 else f"{base_name} {index + 1}"),
                        "models": 1,
                        "models_remaining": 1,
                        "wounds": wounds,
                        "wounds_remaining": wounds,
                        "destroyed": False,
                        "undo": [],
                    }
                )
        if rows:
            return rows
        count = max(1, int(self.quantity or 1))
        for index in range(count):
            key = f"unit:{self.id}:{index}"
            rows.append(
                {
                    "key": key,
                    "model_id": False,
                    "index": index,
                    "name": overrides.get(key) or (self.name if count == 1 else f"{self.name} {index + 1}"),
                    "models": 1,
                    "models_remaining": 1,
                    "wounds": 1,
                    "wounds_remaining": 1,
                    "destroyed": False,
                    "undo": [],
                }
            )
        return rows

    def to_model_profiles_payload(self, include_abilities=True):
        """Model rows for roster detail or match ``unit_state`` profiles.

        Match state keeps chosen weapons (Оружие) but omits abilities: the
        Battle App never reads them from match profiles, and descriptions are
        bulk on large dual-army payloads.
        """
        self.ensure_one()
        rows = []
        for model in self.model_ids:
            row = {
                "id": model.id,
                "name": model.name,
                "quantity": model.quantity,
                "M": model.movement,
                "T": model.toughness,
                "Sv": model.save,
                "W": model.wounds,
                "LD": model.leadership,
                "OC": model.objective_control,
                "InSv": model.invuln_save,
                "Base": model.base,
                "weapons": [
                    {
                        "name": weapon.name,
                        "weapon_type": weapon.weapon_type,
                        "range": weapon.range,
                        "A": weapon.attacks,
                        "skill": weapon.skill,
                        "S": weapon.strength,
                        "AP": weapon.ap,
                        "D": weapon.damage,
                        "keywords": weapon.keywords,
                    }
                    for weapon in model.weapon_ids
                ],
            }
            if include_abilities:
                row["abilities"] = [
                    {
                        "name": ability.name,
                        "description": ability.description or "",
                    }
                    for ability in model.ability_ids
                ]
            rows.append(row)
        return rows

    def to_roster_detail_dict(self):
        self.ensure_one()
        # Canonical key is profiles. Older clients also read models; the PWA
        # treats profiles as the model list when models is absent.
        profiles_payload = self.to_model_profiles_payload()
        return {
            "id": self.id,
            "name": self.name,
            "points": self.points,
            "keywords": self.keywords,
            "quantity": self.quantity,
            "abilities": [
                {
                    "name": ability.name,
                    "description": ability.description or "",
                }
                for ability in self.ability_ids
            ],
            "profiles": profiles_payload,
            "model_rows": self._model_row_seed(),
            "extra_text": self.extra_text or "",
        }

    def rename_for_owner(self, partner, name):
        self.ensure_one()
        self._require_owner(partner)
        cleaned = str(name or "").strip()
        if not cleaned:
            raise UserError("Unit name is required.")
        self.write({"name": cleaned})
        return self.to_roster_detail_dict()

    def rename_model_row_for_owner(self, partner, row_key, name):
        self.ensure_one()
        self._require_owner(partner)
        cleaned = str(name or "").strip()
        if not cleaned:
            raise UserError("Model name is required.")
        row_key = str(row_key or "").strip()
        valid_keys = {str(row.get("key")) for row in self._model_row_seed()}
        if row_key not in valid_keys:
            raise UserError("Unknown model.")
        overrides = self._model_name_override_map()
        overrides[row_key] = cleaned
        self.write({"model_name_overrides": json.dumps(overrides, ensure_ascii=True, sort_keys=True)})
        return self.to_roster_detail_dict()

    def update_extra_text_for_owner(self, partner, text):
        self.ensure_one()
        self._require_owner(partner)
        lines = [line.strip() for line in str(text or "").replace("\r\n", "\n").split("\n")]
        cleaned = "\n".join(line for line in lines if line)
        self.write({"extra_text": cleaned or False})
        return self.to_roster_detail_dict()
