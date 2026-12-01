{
    "name": "WH40k Battle Companion",
    "version": "20.0.1.37.0",
    "category": "Games",
    "summary": "Warhammer 40,000 roster import, matchmaking via QR, and in-game tracking",
    "description": """
WH40k Battle Companion
======================
Import official-app or New Recruit text rosters, manage player profiles,
create matches with QR join codes, and track wounds during games.

Battle App is a standalone PWA at /wh40k/app with JSON API under /wh40k/api/.

20.0.1.37.0 highlights:
- Match unit_state profiles keep chosen weapons for Оружие but omit model abilities (descriptions stay on roster detail).
- Legacy /wh40k/* JSON routes stay as aliases on the same /wh40k/api/* handlers (no duplicate method stubs).
20.0.1.36.0 highlights:
- Text roster import parses/matches once for both create and the preview summary.
- Roster detail prefetches weapons/abilities and sends profiles only (no duplicate models array); the PWA reads profiles when models is absent.
- Wound deltas reuse the allocated line rev (no second MAX) and build line snapshots from the written rows without a re-browse.
20.0.1.35.0 highlights:
- Opening Rosters no longer downloads the full rules catalogue (~1.9MB). Import matching stays on the server.
- Entering or resuming a match reads army rules from match.state host_rules/guest_rules and uses unit_state profiles for stats/weapons. It does not call both roster detail endpoints when those fields are already present.
20.0.1.34.0 highlights:
- JSON / Battlescribe / New Recruit file import is removed. Rosters import only as official-app or New Recruit text (paste or .txt). Existing stored rosters stay as they are.
20.0.1.33.0 highlights:
- Imported roster lines that do not resolve to weapons, characteristics, or rules now live on each unit as editable «Дополнительное» text on the Rosters tab. They no longer show up there as blank weapon rows.
20.0.1.32.0 highlights:
- The Rosters tab uses the same squad-card interactions as the match UI: tap the unit for characteristics, use Модели for per-miniature rows, and Оружие for chosen weapons.
- Roster owners can rename a unit and each concrete model row from the Rosters tab. Those overrides persist on the roster and seed future match model rows for that owner.
20.0.1.31.0 highlights:
- Both armies in a match have an Оружие button on each unit. Either player opens the chosen weapons (name, range, A, skill, S, AP, D). Empty stored stats stay empty, including Storm Shield. Those lines are on /wh40k/api/match/state and /wh40k/api/match/watch for both players. A wound delta stays a line snapshot.
20.0.1.30.0 highlights:
- The opponent sees the same army-rule body, detachment rule body, and stratagem name, CP, and WHEN/TARGET/EFFECT as the list owner. That text is on both roster details, /wh40k/api/match/state, and /wh40k/api/match/watch.
20.0.1.29.0 highlights:
- The roster tab and the owner's army in a match have an Оружие button on each unit. It opens that unit's chosen weapons (name, range, A, skill, S, AP, D). Empty stored stats stay empty, including Storm Shield. The opponent's units have neither the button nor the list. Match state and the opponent roster payload still omit army-rule bodies and stratagem when/target/effect.
20.0.1.28.0 highlights:
- Text export from the official app or New Recruit imports as a roster. Units, model profiles, weapons, detachments, the army rule, and stratagems resolve against the catalogue. The signed-in owner sees that rule text. Match state and the opponent roster payload do not include army-rule bodies, detachment rule bodies, or stratagem when/target/effect.
20.0.1.27.0 highlights:
- Rules catalogue for standard-r4-s1-e1 (every faction) loads for the signed-in player. Match state does not carry army-rule bodies, detachment rule bodies, or stratagem when/target/effect.
20.0.1.26.0 highlights:
- The Характеристики button is gone. Tapping a squad header opens every model's characteristics. Tapping one miniature inside Модели opens only that model's characteristics. A second tap closes them.
- Модели, the per-model +M -M +W -W / destroy / undo controls, and the squad M/W rollup stay. Stat lines stay hidden until a squad or a model is opened.
20.0.1.25.0 highlights:
- Win rate is wins divided by decisive games (wins + losses). Draws stay on the profile and do not move the rate. No decisive games shows 0%.
- Characteristic columns stay closed until the squad is opened. Each squad has a Models button that lists one row per miniature already on the roster.
- Either player can change a model on either roster: +M, -M, +W, -W, destroy, undo. Squad M and W are the sum of those rows.
20.0.1.24.0 highlights:
- Own army cards in an active match carry the same characteristic columns as the opponent (M, T, Sv, W, LD, OC, InSv).
- When the host cancels a QR / join wait, both players leave that screen and the status banner is cleared.
- Either player can record a draw. The match stores result ``draw`` and both players' draw counters move.
20.0.1.23.0 highlights:
- A guest join pushes wh40k.match/updated on wh40k.match.<host partner id> immediately. The host leaves the waiting screen from that socket and does not wait for the /match/watch long-poll. The long-poll still returns as soon as the join commits when the socket is down.
20.0.1.22.0 highlights:
- The Battle App subscribes to the Odoo bus channel wh40k.match.<partner_id> on /websocket. Surrender, wounds, and match finish update the other device from that socket. /wh40k/api/match/watch stays as the fallback when the socket fails, and a finish still wakes an in-flight watch.
- Join and QR links use the system parameter wh40k.public_base_url. web.base.url is used only when it is not a loopback or private address. A private link is labeled as LAN-only.
- Prior 20.0.1.21.0: a finished or cancelled match wakes an in-flight watch immediately. The client goes home from that payload.
- Prior 20.0.1.20.0: wound updates and line-only watch polls return a delta, not the full match.
- Roster unit/weapon/ability counts are stored. Import stays in the request and does not reload matches.
- Prior 20.0.1.19.0: join and app navigations are no longer served from the cached shell.
""",
    "author": "WH40k Companion",
    "license": "LGPL-3",
    "depends": ["base", "web", "web_tour", "mail", "auth_signup", "bus"],
    "data": [
        "security/wh40k_security.xml",
        "security/ir.access.csv",
        "data/mission_data.xml",
        "data/ir_cron_data.xml",
        "views/res_partner_views.xml",
        "views/roster_views.xml",
        "views/mission_views.xml",
        "views/match_views.xml",
        "views/companion_action.xml",
        "views/menus.xml",
        "views/signup_templates.xml",
        "views/pwa_templates.xml",
    ],
    "assets": {
        # Backend: only light polyfills; Battle App no longer mounts here.
        "web.assets_backend": [
            "wh40k_companion/static/src/js/clipboard_polyfill.js",
            "wh40k_companion/static/src/js/tour_resume_guard.js",
        ],
        # Public signup/landing/join pages.
        "wh40k_companion.assets_public": [
            "wh40k_companion/static/src/css/companion.css",
        ],
        # Standalone PWA. Mirror web.assets_backend / point_of_sale.base_app:
        # Bootstrap 5 defines $theme-colors-rgb in _maps.scss. Without it,
        # utilities.scss fails and Odoo serves the red "css error" footer.
        "wh40k_companion.assets_pwa": [
            ("include", "web._assets_helpers"),
            ("include", "web._assets_backend_helpers"),
            "web/static/src/scss/pre_variables.scss",
            "web/static/lib/bootstrap/scss/_variables.scss",
            "web/static/lib/bootstrap/scss/_variables-dark.scss",
            "web/static/lib/bootstrap/scss/_maps.scss",
            ("include", "web._assets_bootstrap_backend"),
            ("include", "web._assets_core"),
            ("remove", "web/static/src/**/*.dark.scss"),
            "wh40k_companion/static/src/pwa/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "application": True,
    "installable": True,
}
