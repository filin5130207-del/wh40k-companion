"""Shared fixtures for wh40k_companion TransactionCase / HttpCase tests."""


class Wh40kPlayerMixin:
    """Create Player/Manager users and thin host/guest rosters."""

    @classmethod
    def _create_wh40k_user(cls, login, name, groups, password=None):
        Users = cls.env["res.users"].with_context(no_reset_password=True)
        vals = {
            "name": name,
            "login": login,
            "email": login,
            "group_ids": [(6, 0, [g.id for g in groups])],
        }
        if password:
            vals["password"] = password
        return Users.create(vals)

    @classmethod
    def _setup_wh40k_players(cls, password=None, prefix=None):
        """Create Player/Manager users with unique logins per test class."""
        player = cls.env.ref("wh40k_companion.group_player")
        manager = cls.env.ref("wh40k_companion.group_manager")
        cls.group_player = player
        cls.group_manager = manager
        # Short unique tag so login + nickname stay unique across test classes.
        tag = prefix or (
            cls.__name__.replace("TestWh40k", "t")
            .replace("Test", "t")
            .lower()[:24]
        )
        cls.user_a = cls._create_wh40k_user(
            f"{tag}_a@example.com", f"{tag} A", [player], password=password
        )
        cls.user_b = cls._create_wh40k_user(
            f"{tag}_b@example.com", f"{tag} B", [player], password=password
        )
        cls.user_stranger = cls._create_wh40k_user(
            f"{tag}_s@example.com",
            f"{tag} Stranger",
            [player],
            password=password,
        )
        cls.user_manager = cls._create_wh40k_user(
            f"{tag}_m@example.com",
            f"{tag} Manager",
            [manager],
            password=password,
        )
        # Nicknames must be globally unique (partner constraint, max practical length).
        cls.user_a.partner_id.wh40k_nickname = f"{tag}_A"
        cls.user_b.partner_id.wh40k_nickname = f"{tag}_B"
        cls.user_stranger.partner_id.wh40k_nickname = f"{tag}_S"
        cls.user_manager.partner_id.wh40k_nickname = f"{tag}_M"
        cls.mission = cls.env["wh40k.mission"].create(
            {"name": f"{tag} Mission", "sequence": 50}
        )

    def _make_tiny_roster(self, user, name="Tiny", points_used=100, points_limit=2000):
        roster = (
            self.env["wh40k.roster"]
            .with_user(user)
            .create(
                {
                    "name": name,
                    "partner_id": user.partner_id.id,
                    "points_used": points_used,
                    "points_limit": points_limit,
                }
            )
        )
        force = (
            self.env["wh40k.force"]
            .with_user(user)
            .create({"name": f"{name} Force", "roster_id": roster.id})
        )
        det = (
            self.env["wh40k.detachment"]
            .with_user(user)
            .create({"name": f"{name} Det", "force_id": force.id})
        )
        unit = (
            self.env["wh40k.unit"]
            .with_user(user)
            .create({"name": f"{name} Unit", "detachment_id": det.id, "quantity": 1})
        )
        self.env["wh40k.model"].with_user(user).create(
            {
                "name": f"{name} Model",
                "unit_id": unit.id,
                "quantity": 2,
                "wounds": "2",
            }
        )
        return roster

    def _import_minimal(self, user, name="Tiny Army", points=100, unit_name="Boyz"):
        """Build a compact parsed roster without the removed JSON importer."""
        parsed = {
            "name": name,
            "points_used": points,
            "points_limit": 2000,
            "forces": [
                {
                    "name": "Army Roster",
                    "catalogue_name": "Orks",
                    "army_rules": [
                        {
                            "name": "Waaagh!",
                            "description": "Fight harder",
                        }
                    ],
                    "detachments": [
                        {
                            "name": "Waaaagh! Tribe",
                            "rules": [
                                {
                                    "name": "Tribe Rule",
                                    "description": "More Dakka",
                                }
                            ],
                            "units": [
                                {
                                    "name": unit_name,
                                    "quantity": 1,
                                    "points": points,
                                    "keywords": "Infantry, Battleline",
                                    "abilities": [
                                        {
                                            "name": "Mob Rule",
                                            "description": "Stay in the fight",
                                        }
                                    ],
                                    "models": [
                                        {
                                            "name": unit_name,
                                            "quantity": 1,
                                            "movement": '6"',
                                            "toughness": "5",
                                            "save": "5+",
                                            "wounds": "1",
                                            "leadership": "7+",
                                            "objective_control": "2",
                                            "weapons": [
                                                {
                                                    "name": "Slugga",
                                                    "weapon_type": "ranged",
                                                    "range": '12"',
                                                    "attacks": "1",
                                                    "skill": "5+",
                                                    "strength": "4",
                                                    "ap": "0",
                                                    "damage": "1",
                                                    "keywords": "Pistol",
                                                }
                                            ],
                                            "abilities": [],
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ],
        }
        return (
            self.env["wh40k.roster"]
            .with_user(user)
            .action_import_parsed(user.partner_id, parsed)
        )

    def _publish_match(self, host_user, host_roster, points="2000"):
        match = (
            self.env["wh40k.match"]
            .with_user(host_user)
            .action_create_for_host(
                host_user.partner_id, host_roster, self.mission, points
            )
        )
        match.with_user(host_user).action_publish()
        return match

    def _activate_match(self, host_user, guest_user, host_roster, guest_roster, points="2000"):
        match = self._publish_match(host_user, host_roster, points=points)
        match.with_user(guest_user).action_accept_invite(guest_user.partner_id)
        match.with_user(guest_user).action_join(guest_user.partner_id, guest_roster)
        return match
