"""Resolve official-app and New Recruit text against the rules catalogue.

Run from the repository root:

    python3 addons/wh40k_companion/static/tests/test_roster_text.py
"""

from __future__ import annotations

import json
import sys
import types
import unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[2]
pkg = types.ModuleType("wh40k_companion")
pkg.__path__ = [str(ADDON)]
sys.modules["wh40k_companion"] = pkg

from wh40k_companion.catalogues.rules_catalogue import (  # noqa: E402
    load_catalogue,
    rule_for_viewer,
)
from wh40k_companion.parsers.roster_text import (  # noqa: E402
    RosterTextParser,
    readable,
    unmatched_gear,
)

FIXTURES = ADDON / "testdata" / "text_rosters"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def storm_shields(matched) -> list[str]:
    rows = []
    for unit in matched["units"]:
        for item in unit["items"]:
            if item.get("kind") != "gear" or item.get("isModel"):
                continue
            if "storm shield" not in (item.get("name") or "").lower():
                continue
            status = (item.get("match") or {}).get("status")
            rows.append(f"{unit['name']}:{status}")
    return rows


def profile_names(item) -> list[str]:
    match = item.get("match") or {}
    if match.get("status") == "weapon" and match.get("weapon"):
        return [match["weapon"]["name"]]
    if match.get("status") == "modes":
        return [weapon["name"] for weapon in match.get("weapons") or []]
    return []


class RosterTextTest(unittest.TestCase):
    def _assert_split_weapons(self, roster, unit_name, expected):
        unit = next(unit for unit in roster["units"] if unit["name"] == unit_name)
        for name, (status, profiles) in expected.items():
            found = [item for item in unit["items"] if item.get("kind") == "gear" and item.get("name") == name]
            self.assertTrue(found, f"{unit_name} missing {name}")
            for item in found:
                self.assertEqual(item["match"]["status"], status, f"{unit_name} {name}")
                self.assertEqual(profile_names(item), profiles, f"{unit_name} {name}")

    @classmethod
    def setUpClass(cls):
        cls.catalogue = load_catalogue()
        cls.gg = RosterTextParser(load("gg.txt"), cls.catalogue).matched()
        cls.auf = RosterTextParser(load("aufsky-drift.txt"), cls.catalogue).matched()
        cls.pact = RosterTextParser(load("blood-pact.txt"), cls.catalogue).matched()

    def test_units_and_detachments_match(self):
        self.assertEqual(self.gg["meta"]["factionRaw"], "Space Wolves")
        self.assertEqual(self.gg["meta"]["factionId"], "space-wolves")
        self.assertEqual(self.gg["meta"]["mission"], "Take and Hold")
        self.assertEqual(self.gg["meta"]["armyRule"]["name"], "Combat Doctrines")
        self.assertGreater(len(self.gg["meta"]["armyRule"]["body"]), 40)
        self.assertEqual(
            [det["id"] for det in self.gg["detachments"]],
            ["assault-brethren", "deathwatch-support", "terminator-storm-force"],
        )
        self.assertTrue(all(unit["datasheetId"] and unit["profiles"] for unit in self.gg["units"]))
        terminators = next(unit for unit in self.gg["units"] if unit["name"] == "Terminator Squad")
        self.assertEqual(terminators["source"], "space-marines")
        deathwatch = next(unit for unit in self.gg["units"] if unit["name"] == "Deathwatch Terminator Squad")
        self.assertEqual(deathwatch["source"], "deathwatch")

        self.assertEqual(self.auf["meta"]["name"], "Ауфский дрифт")
        self.assertEqual(self.auf["meta"]["factionId"], "space-wolves")
        self.assertEqual(self.auf["meta"]["points"], 2000)
        self.assertEqual(
            [det["id"] for det in self.auf["detachments"]],
            ["saga-of-the-beastslayer", "assault-brethren", "stormlance-task-force"],
        )
        self.assertTrue(all(unit["datasheetId"] and unit["profiles"] for unit in self.auf["units"]))

    def test_storm_shield_is_unmatched_weapon(self):
        gg_shields = storm_shields(self.gg)
        auf_shields = storm_shields(self.auf)
        self.assertTrue(gg_shields)
        self.assertTrue(auf_shields)
        self.assertTrue(all(row.endswith(":unmatched") for row in gg_shields), gg_shields)
        self.assertTrue(all(row.endswith(":unmatched") for row in auf_shields), auf_shields)
        self.assertTrue(any("Storm Shield" in row for row in unmatched_gear(self.gg)))

    def test_import_keeps_profiles_and_shared_rules(self):
        imported = RosterTextParser(load("gg.txt"), self.catalogue).parse()
        force = imported["forces"][0]
        self.assertEqual(force["catalogue_name"], "Space Wolves")
        self.assertEqual(force["army_rules"][0]["rule_scope"], "army")
        body = readable(self.gg["meta"]["armyRule"]["body"])
        self.assertEqual(force["army_rules"][0]["description"], body)
        detachments = force["detachments"]
        self.assertEqual(len(detachments), 3)
        self.assertEqual(
            [det["name"] for det in detachments],
            ["Assault Brethren", "Deathwatch Support", "Terminator Storm Force"],
        )
        units = detachments[0]["units"]
        self.assertEqual(len(units), len(self.gg["units"]))
        self.assertEqual(detachments[1]["units"], [])
        logan = next(unit for unit in units if unit["name"] == "Logan Grimnar")
        self.assertEqual(len(logan["models"]), 1)
        profile = logan["models"][0]
        self.assertEqual(profile["movement"], '6"')
        self.assertEqual(profile["toughness"], "6")
        self.assertEqual(profile["save"], "2+")
        self.assertEqual(profile["wounds"], "8")
        self.assertEqual(profile["invuln_save"], "4+")
        weapon_names = [weapon["name"] for weapon in profile["weapons"]]
        self.assertIn("Storm Bolter", weapon_names)
        self.assertIn("Axe Morkai – strike", weapon_names)
        self.assertIn("Axe Morkai – sweep", weapon_names)

        terminators = next(unit for unit in units if unit["name"] == "Terminator Squad")
        by_name = {model["name"]: model for model in terminators["models"]}
        self.assertEqual(by_name["Terminator"]["quantity"], 9)
        self.assertEqual(by_name["Terminator Sergeant"]["quantity"], 1)
        self.assertTrue(by_name["Terminator"]["weapons"])

        wolves = next(unit for unit in units if unit["name"] == "Wolf Guard Terminators")
        self.assertIn("Storm Shield", wolves["extra_text"].splitlines())
        shield_names = [
            weapon["name"]
            for model in wolves["models"]
            for weapon in model["weapons"]
            if weapon["name"].lower() == "storm shield"
        ]
        self.assertFalse(shield_names)

        stratagems = [rule for rule in detachments[0]["rules"] if rule["rule_scope"] == "stratagem"]
        self.assertTrue(stratagems)
        effect = stratagems[0]["effect"]
        self.assertGreater(len(effect), 20)
        owner = rule_for_viewer(
            {
                "name": stratagems[0]["name"],
                "scope": "stratagem",
                "description": "",
                "cp": stratagems[0]["cp"],
                "when": stratagems[0]["when"],
                "target": stratagems[0]["target"],
                "effect": effect,
                "restrictions": stratagems[0]["restrictions"],
            },
            True,
        )
        opponent = rule_for_viewer(
            {
                "name": force["army_rules"][0]["name"],
                "scope": "army",
                "description": body,
                "cp": stratagems[0]["cp"],
                "when": stratagems[0]["when"],
                "target": stratagems[0]["target"],
                "effect": effect,
            },
            False,
        )
        self.assertEqual(rule_for_viewer(
            {
                "name": stratagems[0]["name"],
                "scope": "stratagem",
                "cp": stratagems[0]["cp"],
                "when": stratagems[0]["when"],
                "target": stratagems[0]["target"],
                "effect": effect,
                "restrictions": stratagems[0]["restrictions"],
            },
            True,
        ), rule_for_viewer(
            {
                "name": stratagems[0]["name"],
                "scope": "stratagem",
                "cp": stratagems[0]["cp"],
                "when": stratagems[0]["when"],
                "target": stratagems[0]["target"],
                "effect": effect,
                "restrictions": stratagems[0]["restrictions"],
            },
            False,
        ))
        self.assertEqual(owner["effect"], effect)
        self.assertEqual(owner["name"], stratagems[0]["name"])
        self.assertEqual(owner["cp"], stratagems[0]["cp"])
        self.assertEqual(owner["when"], stratagems[0]["when"])
        self.assertEqual(owner["target"], stratagems[0]["target"])
        self.assertEqual(opponent["name"], force["army_rules"][0]["name"])
        self.assertEqual(opponent["cp"], stratagems[0]["cp"])
        self.assertEqual(opponent["description"], body)
        self.assertEqual(opponent["when"], stratagems[0]["when"])
        self.assertEqual(opponent["target"], stratagems[0]["target"])
        self.assertEqual(opponent["effect"], effect)
        self.assertIn(body[:60], json.dumps(opponent))
        self.assertEqual(imported["points_used"], 1945)
        self.assertEqual(imported["points_limit"], 2000)
        auf_import = RosterTextParser(load("aufsky-drift.txt"), self.catalogue).parse()
        auf_units = auf_import["forces"][0]["detachments"][0]["units"]
        self.assertEqual(len(auf_units), len(self.auf["units"]))
        for unit in auf_units:
            self.assertTrue(unit["models"], unit["name"])
            self.assertTrue(any(model["toughness"] for model in unit["models"]), unit["name"])
        impulsor = next(unit for unit in auf_units if unit["name"] == "Impulsor")
        self.assertIn("Shield Dome", impulsor["extra_text"].splitlines())
        dome_names = [
            weapon["name"]
            for model in impulsor["models"]
            for weapon in model["weapons"]
            if "shield dome" in weapon["name"].lower()
        ]
        self.assertFalse(dome_names)
        self.assertNotIn("Shield Dome", [ability["name"] for ability in impulsor["abilities"]])
        shared = {
            "state": "active",
            "mission": {"name": "Take and Hold", "description": "Hold the centre."},
            "rules": [opponent],
        }
        self.assertEqual(shared["mission"]["description"], "Hold the centre.")
        self.assertEqual(shared["rules"][0]["description"], body)
        self.assertEqual(shared["rules"][0]["when"], stratagems[0]["when"])
        self.assertEqual(shared["rules"][0]["effect"], effect)

    def test_blood_pact_stays_on_the_official_path(self):
        pact = self.pact
        self.assertEqual(pact["meta"]["name"], "BLOOD PACT HEAVY BATTLE GROUP")
        self.assertEqual(pact["meta"]["points"], 2000)
        self.assertEqual(pact["meta"]["limit"], 2000)
        self.assertEqual(pact["meta"]["factionRaw"], "Astra Militarum")
        self.assertEqual(pact["meta"]["factionId"], "astra-militarum")
        self.assertEqual(pact["meta"]["mission"], "Priority Assets")
        self.assertEqual(pact["meta"]["armyRule"]["name"], "Voice of Command")
        self.assertGreater(len(pact["meta"]["armyRule"]["body"]), 40)
        self.assertEqual(
            [(det["id"], det["ruleName"]) for det in pact["detachments"]],
            [
                ("bridgehead-strike", "Fire Zone Purge"),
                ("steel-hammer", "Ceaseless Cannonade"),
            ],
        )
        self.assertEqual(
            [strat["name"] for strat in pact["detachments"][0]["stratagems"]],
            ["On My Position", "Firing Hot", "Servo-Designators"],
        )
        self.assertEqual(
            [strat["name"] for strat in pact["detachments"][1]["stratagems"]],
            [
                "Accuracy Under Pressure",
                "Engine of Wrath",
                "Withering Firepower",
                "Shattering Salvo",
                "Adamantine Behemoth",
                "Imposing Arrival",
            ],
        )
        self.assertEqual(len(pact["units"]), 17)
        self.assertTrue(all(unit["datasheetId"] and unit["profiles"] for unit in pact["units"]))
        priests = [unit for unit in pact["units"] if unit["name"] == "Tech-Priest Enginseer"]
        self.assertEqual([unit["points"] for unit in priests], [60, 45])
        self.assertTrue(
            all(
                unit["source"] == "astra-militarum" and unit["datasheetId"] == "tech-priest-enginseer"
                for unit in priests
            )
        )
        speaker = next(item for item in priests[0]["items"] if item["kind"] == "enhancement")
        self.assertEqual(speaker["name"], "Engine Speaker")
        self.assertEqual(speaker["match"]["status"], "enhancement")
        self.assertEqual(speaker["match"]["enhancement"]["detachmentId"], "steel-hammer")
        stormsword = next(unit for unit in pact["units"] if unit["name"] == "Stormsword")
        killer = next(item for item in stormsword["items"] if item["kind"] == "enhancement")
        self.assertEqual(killer["name"], "Titan Killer")
        self.assertEqual(killer["match"]["status"], "enhancement")
        self.assertEqual(killer["match"]["enhancement"]["points"], 20)

        for unit in pact["units"]:
            for item in unit["items"]:
                if item["kind"] != "gear":
                    continue
                self.assertFalse(item["isModel"], unit["name"])
                status = item["match"]["status"]
                self.assertIn(status, ("weapon", "modes", "unmatched", "ability"), f"{unit['name']} {item['name']}")
                if status == "ability":
                    self.assertEqual(item["name"], "Remote Mine", unit["name"])
                    self.assertEqual(item["match"].get("name"), "Remote Mine")
        self.assertFalse(
            any(item["name"] == "2 Lascannons and 2 Twin Heavy Bolters" for item in stormsword["items"])
        )
        lascannons = next(item for item in stormsword["items"] if item["name"] == "2 Lascannons")
        bolters = next(item for item in stormsword["items"] if item["name"] == "2 Twin Heavy Bolters")
        self.assertEqual(lascannons["match"]["status"], "weapon")
        self.assertEqual(lascannons["match"]["weapon"]["name"], "Lascannon")
        self.assertEqual(bolters["match"]["status"], "weapon")
        self.assertEqual(bolters["match"]["weapon"]["name"], "Twin heavy bolter")
        self._assert_split_weapons(
            pact,
            "Cadian Command Squad",
            {
                "Lasgun": ("weapon", ["Lasgun"]),
                "Regimental Standard": ("unmatched", []),
                "Plasma Gun": ("modes", ["Plasma gun – standard", "Plasma gun – supercharge"]),
                "Close Combat Weapon": ("weapon", ["Close combat weapon"]),
            },
        )
        self._assert_split_weapons(
            pact,
            "Cadian Shock Troops",
            {
                "Bolt Pistol": ("weapon", ["Bolt pistol"]),
                "Chainsword": ("weapon", ["Chainsword"]),
            },
        )
        self._assert_split_weapons(
            pact,
            "Rogal Dorn Commander",
            {
                "Oppressor Cannon": ("weapon", ["Oppressor cannon"]),
                "Coaxial Autocannon": ("weapon", ["Coaxial autocannon"]),
            },
        )
        engineers = [unit for unit in pact["units"] if unit["name"] == "Krieg Combat Engineers"]
        self.assertEqual(len(engineers), 2)
        for unit in engineers:
            self._assert_split_weapons(
                {"units": [unit]},
                "Krieg Combat Engineers",
                {
                    "Combat Shotgun": ("weapon", ["Combat shotgun"]),
                    "Close Combat Weapon": ("weapon", ["Close combat weapon"]),
                    "Remote Mine": ("ability", []),
                },
            )
            mines = [item for item in unit["items"] if item["name"] == "Remote Mine"]
            self.assertEqual(len(mines), 1)
            sheet = next(
                row
                for faction in self.catalogue["factions"]
                if faction["id"] == "astra-militarum"
                for row in faction["units"]
                if row["id"] == "krieg-combat-engineers"
            )
            catalogue_mine = next(ability for ability in sheet["wargearAbilities"] if ability["name"] == "Remote Mine")
            self.assertEqual(mines[0]["match"]["text"], catalogue_mine["text"])
            self.assertNotIn(
                f"{unit['name']} · Remote Mine",
                unmatched_gear({"units": [unit]}),
            )
        for unit in pact["units"]:
            if unit["name"] != "Bullgryn Squad":
                continue
            shields = [item for item in unit["items"] if item["name"] == "Brute Shield"]
            self.assertEqual(len(shields), 1)
            self.assertEqual(shields[0]["match"]["status"], "unmatched")

        logan = next(unit for unit in self.gg["units"] if unit["name"] == "Logan Grimnar")
        tyrnak = next(item for item in logan["items"] if item.get("name") == "Tyrnak and Fenrir")
        self.assertEqual(tyrnak["match"]["status"], "weapon")
        wolves = next(unit for unit in self.auf["units"] if unit["name"] == "Fenrisian Wolves")
        teeth = next(
            item
            for item in wolves["items"]
            if "teeth and claws" in (item.get("name") or "").lower() and not item.get("isModel")
        )
        self.assertEqual(teeth["match"]["status"], "weapon")
        self.assertEqual(teeth["name"].lower(), "teeth and claws")
        impulsors = [unit for unit in self.auf["units"] if unit["name"] == "Impulsor"]
        self.assertTrue(impulsors)
        for unit in impulsors:
            domes = [item for item in unit["items"] if item["name"].lower() == "shield dome"]
            self.assertTrue(domes)
            self.assertTrue(all(item["match"]["status"] == "unmatched" for item in domes))

        terminators = next(unit for unit in self.gg["units"] if unit["name"] == "Terminator Squad")
        self.assertTrue(any(item.get("isModel") and item["name"] == "Terminator" for item in terminators["items"]))
        nested = [
            item
            for item in terminators["items"]
            if item["kind"] == "gear" and not item.get("isModel")
        ]
        self.assertTrue(nested)
        self.assertTrue(all(item["match"]["status"] == "weapon" for item in nested))

        imported = RosterTextParser(load("blood-pact.txt"), self.catalogue).parse()
        force = imported["forces"][0]
        self.assertEqual(force["catalogue_name"], "Astra Militarum")
        self.assertEqual(force["army_rules"][0]["name"], "Voice of Command")
        detachments = force["detachments"]
        self.assertEqual([det["name"] for det in detachments], ["Bridgehead Strike", "Steel Hammer"])
        for det in detachments:
            scopes = [rule["rule_scope"] for rule in det["rules"]]
            self.assertEqual(scopes.count("detachment"), 1)
            self.assertGreaterEqual(scopes.count("stratagem"), 3)
        units = detachments[0]["units"]
        self.assertEqual(len(units), 17)
        self.assertEqual(detachments[1]["units"], [])
        imported_priests = [unit for unit in units if unit["name"] == "Tech-Priest Enginseer"]
        self.assertEqual(len(imported_priests), 2)
        self.assertTrue(all(unit["models"][0]["toughness"] for unit in imported_priests))
        self.assertIn("Engine Speaker", [ability["name"] for ability in imported_priests[0]["abilities"]])
        expected_model_counts = {
            "Cadian Shock Troops": [10],
            "Bullgryn Squad": [3, 3],
            "Krieg Combat Engineers": [5, 5],
            "Tempestus Aquilons": [10],
            "Scout Sentinels": [1, 1],
        }
        for unit_name, expected_counts in expected_model_counts.items():
            seen = [
                sum(model["quantity"] for model in unit["models"])
                for unit in units
                if unit["name"] == unit_name
            ]
            self.assertEqual(seen, expected_counts, unit_name)
        sword = next(unit for unit in units if unit["name"] == "Stormsword")
        sword_weapons = [weapon["name"] for model in sword["models"] for weapon in model["weapons"]]
        self.assertIn("Titan Killer", [ability["name"] for ability in sword["abilities"]])
        self.assertNotIn("2 Lascannons and 2 Twin Heavy Bolters", sword_weapons)
        self.assertIn("Lascannon", sword_weapons)
        self.assertIn("Twin heavy bolter", sword_weapons)
        self.assertTrue(any("Stormsword siege cannon" == name for name in sword_weapons))

        faction = next(row for row in self.catalogue["factions"] if row["id"] == "astra-militarum")
        sheet = next(unit for unit in faction["units"] if unit["id"] == "krieg-combat-engineers")
        mine_text = readable(
            next(ability["text"] for ability in sheet["wargearAbilities"] if ability["name"] == "Remote Mine")
        )
        self.assertGreater(len(mine_text), 40)
        imported_engineers = [unit for unit in units if unit["name"] == "Krieg Combat Engineers"]
        self.assertEqual(len(imported_engineers), 2)
        for unit in imported_engineers:
            self.assertNotIn("Remote Mine", [ability["name"] for ability in unit["abilities"]])
            self.assertIn("Remote Mine: Once per battle, at the start of your Shooting phase", unit["extra_text"])
            self.assertIn("Designer’s Note: Place a Remote Mine token next to the unit", unit["extra_text"])
            weapon_names = [weapon["name"] for model in unit["models"] for weapon in model["weapons"]]
            self.assertNotIn("Remote Mine", weapon_names)
        command = next(unit for unit in units if unit["name"] == "Cadian Command Squad")
        self.assertIn("Regimental Standard", command["extra_text"].splitlines())
        command_weapons = [weapon["name"] for model in command["models"] for weapon in model["weapons"]]
        self.assertNotIn("Regimental Standard", command_weapons)
        self.assertNotIn("Regimental Standard", [ability["name"] for ability in command["abilities"]])
        bullgryn = next(unit for unit in units if unit["name"] == "Bullgryn Squad")
        self.assertIn("Brute Shield", bullgryn["extra_text"].splitlines())
        bullgryn_weapons = [weapon["name"] for model in bullgryn["models"] for weapon in model["weapons"]]
        self.assertNotIn("Brute Shield", bullgryn_weapons)
        self.assertNotIn("Brute Shield", [ability["name"] for ability in bullgryn["abilities"]])


if __name__ == "__main__":
    unittest.main()
