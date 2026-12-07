/** @odoo-module **/

import { whenReady } from "@odoo/owl";
import { mountComponent } from "@web/env";
import { Wh40kCompanionApp } from "./companion_app";

whenReady(() => {
    const boot = document.getElementById("wh40k-boot");
    mountComponent(Wh40kCompanionApp, document.body, {
        name: "WH40k Battle App",
    })
        .then(function () {
            if (boot) {
                boot.remove();
            }
        })
        .catch(function () {
            const note = boot && boot.querySelector("[data-wh40k-boot-note]");
            if (note) {
                note.textContent = "Could not start Battle App. Reload the page.";
            }
        });
    // Register service worker for installable shell / static asset cache.
    if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/wh40k/sw.js", { scope: "/wh40k/" }).catch(() => {
            // Non-fatal: PWA still works without offline shell.
        });
    }
});
