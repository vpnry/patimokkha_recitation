#!/usr/bin/env python3
"""Build a self-contained offline HTML recitation page for Bhikkhu Pātimokkha.

Combines Pāḷi text from pati_mokkha.xml with aligned English and Vietnamese
translations from tipitakapali.org (vin04t.nrf, chapter 0).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_API = "https://api.tipitakapali.org/api/book/vin04t.nrf/chapter/0/translation"
CORRUPT_EN_15_PREFIX = (
    "16. ‘I will not sit among the houses swaying my body,’ "
    "this is a training to be done."
)
FIXED_EN_15_PREFIX = "Venerable sirs, let the Saṅgha listen to me."

HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="color-scheme" content="light dark" />
    <link rel="manifest" href="./manifest.webmanifest" />
    <link rel="icon" href="./icon.svg" type="image/svg+xml" />
    <link rel="icon" href="./favicon-32x32.png" sizes="32x32" type="image/png" />
    <link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png" />
    <meta name="theme-color" content="#000000" />
    <meta name="apple-mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
    <meta name="apple-mobile-web-app-title" content="Pātimokkha" />
    <title>Bhikkhupātimokkha Recitation | Pāḷi · EN · VI</title>
    <script>
      (function () {
        var root = document.documentElement;
        var meta = document.querySelector('meta[name="color-scheme"]');
        try {
          var scheme = localStorage.getItem("patimokkha_recite_scheme");
          if (scheme === "light" || scheme === "dark") {
            if (meta) meta.content = scheme;
            root.setAttribute("data-theme", scheme);
          } else {
            if (meta) meta.content = "light dark";
            root.removeAttribute("data-theme");
          }
        } catch (e) {}

        var hideRules = "true";
        var meaning = "off";
        var peekLang = "both";
        var fontSize = 22;
        var textAlign = "justify";
        try {
          var raw = localStorage.getItem("patimokkha_recite_settings");
          if (raw) {
            var s = JSON.parse(raw);
            if (typeof s.hideRules === "boolean") {
              hideRules = s.hideRules ? "true" : "false";
            }
            if (
              s.meaning === "off" ||
              s.meaning === "en" ||
              s.meaning === "vi" ||
              s.meaning === "both"
            ) {
              meaning = s.meaning;
            }
            if (
              s.peekLang === "en" ||
              s.peekLang === "vi" ||
              s.peekLang === "both"
            ) {
              peekLang = s.peekLang;
            }
            if (typeof s.fontSize === "number" && s.fontSize >= 14 && s.fontSize <= 64) {
              fontSize = Math.round(s.fontSize);
            }
            if (s.textAlign === "left" || s.textAlign === "justify") {
              textAlign = s.textAlign;
            }
          }
        } catch (e) {}
        root.setAttribute("data-hide-rules", hideRules);
        root.setAttribute("data-meaning", meaning);
        root.setAttribute("data-peek-lang", peekLang);
        root.setAttribute("data-align", textAlign);
        root.style.setProperty("--font-size", fontSize + "px");
      })();
    </script>
    <style>
      :root {
        color-scheme: light dark;

        --bg-light: #fdfdfc;
        --bg-dark: #000000;
        --text-light: #1f2328;
        --text-dark: #f0f0f0;
        --muted-light: #57606a;
        --muted-dark: #a0a0a0;
        --surface-light: #f6f5f0;
        --surface-dark: #111111;
        --surface-elev-light: rgba(246, 245, 240, 0.92);
        --surface-elev-dark: rgba(17, 17, 17, 0.92);
        --border-light: #e2e0d5;
        --border-dark: #262626;
        --accent-light: #8b2500;
        --accent-dark: #e07a3c;
        --accent-text-light: #ffffff;
        --accent-text-dark: #140903;
        --hover-light: #eae8dd;
        --hover-dark: #1a1a1a;
        --en-light: #772e03;
        --en-dark: #d8b4fe;
        --vi-light: #1e3a8a;
        --vi-dark: #93c5fd;
        --scrollbar-track-light: #f6f5f0;
        --scrollbar-track-dark: #000000;
        --scrollbar-thumb-light: #8c959f;
        --scrollbar-thumb-dark: #4d4d4d;

        /* Fallback defaults (light) */
        --bg: var(--bg-light);
        --text: var(--text-light);
        --muted: var(--muted-light);
        --surface: var(--surface-light);
        --surface-elev: var(--surface-elev-light);
        --border: var(--border-light);
        --accent: var(--accent-light);
        --accent-text: var(--accent-text-light);
        --hover: var(--hover-light);
        --en-color: var(--en-light);
        --vi-color: var(--vi-light);
        --scrollbar-track: var(--scrollbar-track-light);
        --scrollbar-thumb: var(--scrollbar-thumb-light);

        --font-size: 22px;
        --pali-font: "Noto Sans", "DejaVu Sans", "Times Ext Roman", "Indic Times", "Doulos SIL", "Tahoma", "Arial Unicode MS", "Gentium", sans-serif;
        --ui-font: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }

      :root:has(> head > meta[name="color-scheme"][content="dark"]) {
        color-scheme: dark;
      }
      :root:has(> head > meta[name="color-scheme"][content="light"]) {
        color-scheme: light;
      }

      @media (prefers-color-scheme: dark) {
        :root:not([data-theme="light"]) {
          --bg: var(--bg-dark);
          --text: var(--text-dark);
          --muted: var(--muted-dark);
          --surface: var(--surface-dark);
          --surface-elev: var(--surface-elev-dark);
          --border: var(--border-dark);
          --accent: var(--accent-dark);
          --accent-text: var(--accent-text-dark);
          --hover: var(--hover-dark);
          --en-color: var(--en-dark);
          --vi-color: var(--vi-dark);
          --scrollbar-track: var(--scrollbar-track-dark);
          --scrollbar-thumb: var(--scrollbar-thumb-dark);
        }
      }

      :root[data-theme="dark"] {
        --bg: var(--bg-dark);
        --text: var(--text-dark);
        --muted: var(--muted-dark);
        --surface: var(--surface-dark);
        --surface-elev: var(--surface-elev-dark);
        --border: var(--border-dark);
        --accent: var(--accent-dark);
        --accent-text: var(--accent-text-dark);
        --hover: var(--hover-dark);
        --en-color: var(--en-dark);
        --vi-color: var(--vi-dark);
        --scrollbar-track: var(--scrollbar-track-dark);
        --scrollbar-thumb: var(--scrollbar-thumb-dark);
      }

      @supports (color: light-dark(white, black)) {
        :root {
          --bg: light-dark(var(--bg-light), var(--bg-dark));
          --text: light-dark(var(--text-light), var(--text-dark));
          --muted: light-dark(var(--muted-light), var(--muted-dark));
          --surface: light-dark(var(--surface-light), var(--surface-dark));
          --surface-elev: light-dark(var(--surface-elev-light), var(--surface-elev-dark));
          --border: light-dark(var(--border-light), var(--border-dark));
          --accent: light-dark(var(--accent-light), var(--accent-dark));
          --accent-text: light-dark(var(--accent-text-light), var(--accent-text-dark));
          --hover: light-dark(var(--hover-light), var(--hover-dark));
          --en-color: light-dark(var(--en-light), var(--en-dark));
          --vi-color: light-dark(var(--vi-light), var(--vi-dark));
          --scrollbar-track: light-dark(var(--scrollbar-track-light), var(--scrollbar-track-dark));
          --scrollbar-thumb: light-dark(var(--scrollbar-thumb-light), var(--scrollbar-thumb-dark));
        }
      }

      :root {
        accent-color: var(--accent);
        scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
      }

      @supports not (scrollbar-color: auto) {
        ::-webkit-scrollbar {
          width: 10px;
          height: 10px;
        }
        ::-webkit-scrollbar-track {
          background: var(--scrollbar-track);
        }
        ::-webkit-scrollbar-thumb {
          background: var(--scrollbar-thumb);
          border-radius: 5px;
        }
      }

      *,
      *::before,
      *::after {
        box-sizing: border-box;
      }

      html {
        -webkit-text-size-adjust: 100%;
      }

      body {
        margin: 0;
        padding: 0;
        background-color: var(--bg);
        color: var(--text);
        font-family: var(--pali-font);
        line-height: 1.75;
      }

      /* Top minimal controls */
      .icon-btn {
        position: fixed;
        top: max(12px, env(safe-area-inset-top));
        z-index: 950;
        width: 44px;
        height: 44px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: var(--surface-elev);
        color: var(--text);
        border: 1px solid var(--border);
        border-radius: 12px;
        cursor: pointer;
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
        transition: background-color 0.15s ease, transform 0.1s ease;
      }
      .icon-btn:hover {
        background: var(--surface);
      }
      .icon-btn:active {
        transform: scale(0.96);
      }
      .icon-btn svg {
        width: 20px;
        height: 20px;
        fill: currentColor;
      }
      .btn-toc {
        left: max(12px, env(safe-area-inset-left));
      }
      .btn-settings {
        right: max(12px, env(safe-area-inset-right));
      }

      /* Settings popover panel */
      .settings-panel {
        position: fixed;
        top: calc(max(12px, env(safe-area-inset-top)) + 52px);
        right: max(12px, env(safe-area-inset-right));
        z-index: 960;
        width: min(336px, calc(100vw - 24px));
        max-height: calc(100svh - 140px);
        overflow-y: auto;
        background: var(--surface);
        color: var(--text);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 16px;
        font-family: var(--ui-font);
        font-size: 0.9rem;
        line-height: 1.4;
        box-shadow: 0 16px 40px rgba(0, 0, 0, 0.24);
        display: flex;
        flex-direction: column;
        gap: 14px;
      }
      .settings-panel[hidden] {
        display: none;
      }
      .settings-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-bottom: 8px;
        border-bottom: 1px solid var(--border);
      }
      .settings-title {
        font-weight: 600;
        font-size: 0.95rem;
        margin: 0;
      }
      .settings-close {
        background: transparent;
        border: 0;
        color: var(--muted);
        width: 32px;
        height: 32px;
        border-radius: 8px;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.2rem;
      }
      .settings-close:hover {
        background: var(--hover);
        color: var(--text);
      }
      .setting-group {
        display: flex;
        flex-direction: column;
        gap: 6px;
      }
      .setting-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }
      .setting-label {
        font-weight: 500;
        font-size: 0.85rem;
        color: var(--text);
      }
      .setting-label-row {
        display: flex;
        align-items: baseline;
        gap: 6px;
      }
      .setting-link {
        font-size: 0.78rem;
        font-weight: 500;
        color: var(--accent);
        text-decoration: none;
      }
      .setting-link:hover {
        text-decoration: underline;
        text-underline-offset: 2px;
      }
      .setting-link:focus-visible {
        outline: 2px solid var(--accent);
        outline-offset: 2px;
        border-radius: 4px;
      }
      .setting-value {
        font-size: 0.82rem;
        color: var(--muted);
        font-variant-numeric: tabular-nums;
      }
      .setting-hint {
        margin: 0;
        font-size: 0.78rem;
        color: var(--muted);
      }

      .toggle-btn {
        padding: 7px 12px;
        border-radius: 8px;
        border: 1px solid var(--border);
        background: var(--bg);
        color: var(--text);
        font-family: var(--ui-font);
        font-size: 0.83rem;
        font-weight: 500;
        cursor: pointer;
        min-width: 84px;
        text-align: center;
      }
      .toggle-btn[aria-pressed="true"] {
        background: var(--accent);
        color: var(--accent-text);
        border-color: transparent;
      }

      .segmented {
        display: grid;
        grid-auto-flow: column;
        grid-auto-columns: 1fr;
        background: var(--bg);
        border: 1px solid var(--border);
        border-radius: 9px;
        padding: 3px;
        gap: 3px;
      }
      .segmented button {
        border: 0;
        background: transparent;
        color: var(--muted);
        padding: 6px 6px;
        border-radius: 6px;
        font-family: var(--ui-font);
        font-size: 0.8rem;
        font-weight: 500;
        cursor: pointer;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .segmented button:hover {
        color: var(--text);
      }
      .segmented button[aria-pressed="true"] {
        background: var(--accent);
        color: var(--accent-text);
      }

      .range-row {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .range-row input[type="range"] {
        flex: 1;
        min-width: 0;
        cursor: pointer;
      }
      .step-btn {
        width: 34px;
        height: 32px;
        border: 1px solid var(--border);
        border-radius: 8px;
        background: var(--bg);
        color: var(--text);
        font-family: var(--ui-font);
        font-size: 0.85rem;
        font-weight: 600;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
      }
      .step-btn:hover {
        background: var(--hover);
      }
      .setting-select {
        width: 100%;
        padding: 7px 10px;
        border-radius: 9px;
        border: 1px solid var(--border);
        background: var(--bg);
        color: var(--text);
        font-family: var(--ui-font);
        font-size: 0.84rem;
        cursor: pointer;
      }
      .setting-select:focus-visible {
        outline: 2px solid var(--accent);
        outline-offset: 2px;
      }

      /* Reader layout */
      .reader {
        max-width: 740px;
        margin: 0 auto;
        padding: 72px 20px 45vh;
      }

      .recite-note {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 1.8em;
        font-family: var(--ui-font);
        font-size: 0.86rem;
        line-height: 1.55;
      }
      .recite-note summary {
        cursor: pointer;
        font-weight: 600;
        color: var(--accent);
        list-style-position: inside;
      }
      .recite-note[open] summary {
        margin-bottom: 8px;
      }
      .recite-note p {
        margin: 0;
        opacity: 0.92;
      }
      .recite-note p + p {
        margin-top: 8px;
      }
      .recite-note-en {
        color: var(--en-color);
      }
      .recite-note-vi {
        color: var(--vi-color);
      }
      .recite-note a {
        color: var(--accent);
        text-decoration: underline;
        text-underline-offset: 2px;
      }

      .entry {
        margin-bottom: 1.05em;
        border-radius: 10px;
        transition: background-color 0.15s ease;
      }
      html[data-meaning="off"] .entry {
        cursor: pointer;
        padding: 4px 8px;
        margin-left: -8px;
        margin-right: -8px;
      }
      html[data-meaning="off"] .entry:hover {
        background-color: var(--hover);
      }
      html[data-meaning="off"] .entry.peek {
        background-color: var(--hover);
      }

      .pali {
        margin: 0;
        font-size: var(--font-size);
        line-height: 1.75;
        overflow-wrap: break-word;
      }

      .entry-book {
        text-align: center;
        margin-top: 0.4em;
        margin-bottom: 0.25em;
      }
      .entry-book .pali {
        font-size: calc(var(--font-size) * 1.35);
        font-weight: 700;
        letter-spacing: 0.02em;
      }

      .entry-chapter {
        text-align: center;
        margin-bottom: 1.5em;
      }
      .entry-chapter .pali {
        font-size: calc(var(--font-size) * 1.15);
        font-weight: 600;
        color: var(--accent);
      }

      .entry-subhead {
        margin-top: 2.2em;
        margin-bottom: 0.85em;
        padding-top: 0.8em;
        border-top: 1px solid var(--border);
        text-align: center;
        scroll-margin-top: 64px;
      }
      .entry-subhead .pali {
        font-size: calc(var(--font-size) * 1.18);
        font-weight: 700;
        color: var(--accent);
      }

      .entry-centre {
        text-align: center;
        margin-top: 1em;
        margin-bottom: 0.7em;
      }
      .entry-namo {
        margin-top: 0.2em;
        margin-bottom: 1.2em;
      }
      .entry-namo .pali {
        font-style: italic;
      }
      .entry-closing {
        margin-top: 1.1em;
        margin-bottom: 1.3em;
      }
      .entry-closing .pali {
        font-style: italic;
        color: var(--muted);
      }

      .entry.is-rule-name {
        margin-top: 1.25em;
        margin-bottom: 0.25em;
        text-align: center;
      }
      .entry.is-rule-name .pali {
        font-size: calc(var(--font-size) * 0.92);
        font-weight: 600;
        color: var(--accent);
      }

      html[data-hide-rules="true"] .entry.is-rule-name {
        display: none;
      }

      .entry-gatha {
        margin-bottom: 0.2em;
        padding-left: 1.5rem;
      }
      .entry-gatha .pali {
        font-style: italic;
      }
      .entry-gatha-last {
        margin-bottom: 1.1em;
      }

      .paranum {
        font-weight: 700;
        color: var(--accent);
        margin-right: 0.22em;
      }
      .pali strong {
        color: var(--accent);
      }
      html[data-align="justify"] .entry-body .pali,
      html[data-align="justify"] .entry-body .meaning {
        text-align: justify;
      }
      html[data-align="left"] .entry-body .pali,
      html[data-align="left"] .entry-body .meaning {
        text-align: left;
      }

      /* Meanings */
      .meaning {
        display: none;
        margin-top: 0.45em;
        margin-bottom: 0.2em;
        font-family: var(--ui-font);
        font-size: max(14px, calc(var(--font-size) * 0.74));
        line-height: 1.58;
      }
      .meaning p {
        margin: 0;
      }
      .meaning p + p {
        margin-top: 0.35em;
      }
      .meaning-en,
      .meaning-vi {
        display: none;
        opacity: 0.92;
        padding: 0.1em 0;
      }
      .meaning-en {
        color: var(--en-color);
      }
      .meaning-vi {
        color: var(--vi-color);
      }

      html[data-meaning="en"] .meaning,
      html[data-meaning="en"] .meaning-en {
        display: block;
      }
      html[data-meaning="vi"] .meaning,
      html[data-meaning="vi"] .meaning-vi {
        display: block;
      }
      html[data-meaning="both"] .meaning,
      html[data-meaning="both"] .meaning-en,
      html[data-meaning="both"] .meaning-vi {
        display: block;
      }

      html[data-meaning="off"] .entry.peek .meaning {
        display: block;
      }
      html[data-meaning="off"][data-peek-lang="en"] .entry.peek .meaning-en {
        display: block;
      }
      html[data-meaning="off"][data-peek-lang="vi"] .entry.peek .meaning-vi {
        display: block;
      }
      html[data-meaning="off"][data-peek-lang="both"] .entry.peek .meaning-en,
      html[data-meaning="off"][data-peek-lang="both"] .entry.peek .meaning-vi {
        display: block;
      }

      /* Floating Auto-Scroll Pill */
      .scroll-pill {
        position: fixed;
        right: max(14px, env(safe-area-inset-right));
        bottom: max(16px, env(safe-area-inset-bottom));
        z-index: 920;
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 5px;
        border-radius: 999px;
        background: var(--surface-elev);
        color: var(--text);
        border: 1px solid var(--border);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        box-shadow: 0 8px 28px rgba(0, 0, 0, 0.2);
        font-family: var(--ui-font);
      }
      .pill-step {
        width: 34px;
        height: 36px;
        border: 0;
        border-radius: 999px;
        background: transparent;
        color: var(--text);
        font-size: 1.05rem;
        font-weight: 600;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
      }
      .pill-step:hover {
        background: var(--hover);
      }
      .pill-play {
        height: 38px;
        min-width: 44px;
        padding: 0 12px;
        border: 0;
        border-radius: 999px;
        background: var(--surface);
        color: var(--text);
        border: 1px solid var(--border);
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        font-size: 0.82rem;
        font-weight: 600;
        font-variant-numeric: tabular-nums;
      }
      .pill-play[aria-pressed="true"] {
        background: var(--accent);
        color: var(--accent-text);
        border-color: transparent;
      }
      .pill-play svg {
        width: 16px;
        height: 16px;
        fill: currentColor;
        flex-shrink: 0;
      }
      .pill-play .icon-pause {
        display: none;
      }
      .pill-play[aria-pressed="true"] .icon-play {
        display: none;
      }
      .pill-play[aria-pressed="true"] .icon-pause {
        display: block;
      }

      /* Navigation Drawer (<dialog>) */
      .Drawer {
        --drawer-width: min(21em, 82dvw, 100dvw - 24px);
        --drawer-backdrop: 0;
        inset: 0;
        width: auto;
        height: auto;
        max-width: none;
        max-height: none;
        margin: 0;
        padding: 0;
        background: transparent;
        border: 0;
        overflow: visible;
      }
      .Drawer::backdrop {
        background: #000;
        opacity: calc(var(--drawer-backdrop) / 2);
      }
      .Drawer-scroller {
        position: relative;
        display: grid;
        grid-template-columns: var(--drawer-width) 100%;
        overflow-x: scroll;
        overscroll-behavior: none;
        scrollbar-width: none;
        scroll-snap-type: x mandatory;
      }
      .Drawer-scroller::-webkit-scrollbar {
        display: none;
      }
      @media (prefers-reduced-motion: no-preference) {
        .Drawer-scroller {
          scroll-behavior: smooth;
        }
      }
      .Drawer-scroller::after {
        content: "";
        scroll-snap-align: end;
        scroll-initial-target: nearest;
      }
      .Drawer-sheet {
        display: grid;
        grid-template-rows: auto 1fr;
        height: 100svh;
        background: var(--surface);
        color: var(--text);
        border-right: 1px solid var(--border);
        overflow-y: auto;
        scroll-snap-align: start;
        scrollbar-width: thin;
        font-family: var(--ui-font);
      }
      .Drawer-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: max(14px, env(safe-area-inset-top)) 14px 12px 18px;
        border-bottom: 1px solid var(--border);
      }
      .Drawer-title {
        margin: 0;
        font-size: 0.98rem;
        font-weight: 700;
        color: var(--text);
      }
      .Drawer-close {
        width: 36px;
        height: 36px;
        border: 1px solid var(--border);
        border-radius: 9px;
        background: var(--bg);
        color: var(--text);
        font-size: 1.2rem;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
      }
      .Drawer-close:hover {
        background: var(--hover);
      }
      .Drawer-list {
        list-style: none;
        margin: 0;
        padding: 8px 10px max(24px, env(safe-area-inset-bottom));
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .Drawer-link {
        display: flex;
        flex-direction: column;
        gap: 2px;
        padding: 10px 12px;
        border-radius: 9px;
        text-decoration: none;
        color: var(--text);
        border-left: 3px solid transparent;
      }
      .Drawer-link:hover {
        background: var(--hover);
      }
      .Drawer-link.active {
        background: var(--hover);
        border-left-color: var(--accent);
      }
      .Drawer-link-pali {
        font-family: var(--pali-font);
        font-size: 1rem;
        font-weight: 600;
      }
      .Drawer-link-sub {
        font-size: 0.78rem;
        color: var(--muted);
      }

      @supports (animation-timeline: scroll()) {
        .Drawer {
          timeline-scope: --drawer-fade;
          animation: fade-drawer-backdrop linear both;
          animation-timeline: --drawer-fade;
        }
        .Drawer-scroller {
          scroll-timeline: --drawer-fade x;
        }
        @property --drawer-backdrop {
          syntax: "<number>";
          inherits: true;
          initial-value: 0;
        }
        @keyframes fade-drawer-backdrop {
          0% {
            --drawer-backdrop: 1;
          }
          100% {
            --drawer-backdrop: 0;
          }
        }
      }

      @media (max-width: 600px) {
        .reader {
          padding: 66px 15px 45vh;
        }
        .entry-gatha {
          padding-left: 0.9rem;
        }
      }

      @media print {
        .icon-btn,
        .settings-panel,
        .scroll-pill,
        .Drawer {
          display: none !important;
        }
        .reader {
          max-width: none;
          padding: 0;
        }
      }
    </style>
  </head>
  <body>
    <button
      class="icon-btn btn-toc"
      id="btn-toc"
      type="button"
      aria-label="Sections"
      aria-controls="toc-drawer"
      aria-expanded="false"
      title="Jump to section"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 6h16v2H4V6zm0 5h16v2H4v-2zm0 5h11v2H4v-2z" />
      </svg>
    </button>

    <button
      class="icon-btn btn-settings"
      id="btn-settings"
      type="button"
      aria-label="Display settings"
      aria-controls="settings-panel"
      aria-expanded="false"
      title="Display & recitation settings"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path
          d="M19.14 12.94c.04-.3.06-.61.06-.94s-.02-.64-.07-.94l2.03-1.58a.5.5 0 0 0 .12-.64l-1.92-3.32a.5.5 0 0 0-.6-.22l-2.39.96a7.1 7.1 0 0 0-1.62-.94l-.36-2.54A.5.5 0 0 0 13.9 2h-3.8a.5.5 0 0 0-.49.42l-.36 2.54c-.58.23-1.12.54-1.62.94l-2.39-.96a.5.5 0 0 0-.6.22L2.72 8.48a.5.5 0 0 0 .12.64l2.03 1.58c-.05.3-.07.62-.07.94s.02.64.07.94l-2.03 1.58a.5.5 0 0 0-.12.64l1.92 3.32a.5.5 0 0 0 .6.22l2.39-.96c.5.4 1.04.72 1.62.94l.36 2.54a.5.5 0 0 0 .49.42h3.8a.5.5 0 0 0 .49-.42l.36-2.54c.58-.23 1.12-.54 1.62-.94l2.39.96a.5.5 0 0 0 .6-.22l1.92-3.32a.5.5 0 0 0-.12-.64l-2.03-1.58zM12 15.5A3.5 3.5 0 1 1 12 8.5a3.5 3.5 0 0 1 0 7z"
        />
      </svg>
    </button>

    <aside
      class="settings-panel"
      id="settings-panel"
      aria-label="Display settings"
      hidden
    >
      <div class="settings-header">
        <h2 class="settings-title">Recitation Settings</h2>
        <button
          class="settings-close"
          id="settings-close"
          type="button"
          aria-label="Close settings"
        >
          &times;
        </button>
      </div>

      <div class="setting-group">
        <div class="setting-row">
          <span class="setting-label">Rule Names (Sikkhāpada)</span>
          <button
            class="toggle-btn"
            id="btn-toggle-rules"
            type="button"
            aria-pressed="true"
          >
            Hidden
          </button>
        </div>
        <p class="setting-hint">Shortcut: R</p>
      </div>

      <div class="setting-group">
        <span class="setting-label">Meanings</span>
        <div class="segmented" role="group" aria-label="Meaning display mode">
          <button type="button" data-meaning-opt="off" aria-pressed="true">Off</button>
          <button type="button" data-meaning-opt="en" aria-pressed="false">EN</button>
          <button type="button" data-meaning-opt="vi" aria-pressed="false">VI</button>
          <button type="button" data-meaning-opt="both" aria-pressed="false">EN+VI</button>
        </div>
        <p class="setting-hint">When Off, tap any paragraph to peek · Shortcut: M</p>
      </div>

      <div class="setting-group">
        <div class="setting-row">
          <label class="setting-label" for="font-size-slider">Font Size</label>
          <span class="setting-value" id="font-size-val">22px</span>
        </div>
        <div class="range-row">
          <button class="step-btn" id="font-smaller" type="button" aria-label="Decrease font size">
            A&minus;
          </button>
          <input
            type="range"
            id="font-size-slider"
            min="14"
            max="64"
            step="1"
            value="22"
          />
          <button class="step-btn" id="font-larger" type="button" aria-label="Increase font size">
            A+
          </button>
        </div>
      </div>

      <div class="setting-group">
        <span class="setting-label">Text Align</span>
        <div class="segmented" role="group" aria-label="Text alignment">
          <button type="button" data-align-opt="justify" aria-pressed="true">Justified</button>
          <button type="button" data-align-opt="left" aria-pressed="false">Left</button>
        </div>
      </div>

      <div class="setting-group">
        <div class="setting-label-row">
          <label class="setting-label" for="script-select">Pāḷi Script</label>
          <a
            class="setting-link"
            href="https://github.com/Path-Nirvana-Foundation/pali-script-converter"
            target="_blank"
            rel="noopener noreferrer"
          >[Converter]</a>
        </div>
        <select class="setting-select" id="script-select">
          <option value="ro">Roman</option>
          <option value="si">Sinhala - සිංහල</option>
          <option value="hi">Devanagari - नागरी</option>
          <option value="thai">Thai - ไทย</option>
          <option value="laos">Lao - ລາວ</option>
          <option value="my">Myanmar - ဗမာစာ</option>
          <option value="km">Khmer - ភាសាខ្មែរ</option>
          <option value="beng">Bengali - বাংলা</option>
          <option value="gurm">Gurmukhi - ਗੁਰਮੁਖੀ</option>
          <option value="tham">Tai Tham - ᨴᩱᨿᨵᨾ᩠ᨾ</option>
          <option value="guja">Gujarati - ગુજરાતી</option>
          <option value="telu">Telugu - తెలుగు</option>
          <option value="kann">Kannada - ಕನ್ನಡ</option>
          <option value="mala">Malayalam - മലയാളം</option>
          <option value="brah">Brahmi - 𑀩𑁆𑀭𑀸𑀳𑁆𑀫𑀻</option>
          <option value="tibt">Tibetan - བོད་སྐད།</option>
          <option value="cyrl">Cyrillic - кириллица</option>
        </select>
      </div>

      <div class="setting-group">
        <span class="setting-label">Theme</span>
        <div class="segmented" role="group" aria-label="Color theme">
          <button type="button" data-theme-opt="auto" aria-pressed="true" id="theme-auto-btn">
            Auto
          </button>
          <button type="button" data-theme-opt="light" aria-pressed="false">Light</button>
          <button type="button" data-theme-opt="dark" aria-pressed="false">Dark</button>
        </div>
      </div>

      <div class="setting-group">
        <div class="setting-row">
          <label class="setting-label" for="speed-slider">Auto-Scroll Speed</label>
          <span class="setting-value" id="speed-slider-val">32 px/s</span>
        </div>
        <div class="range-row">
          <input
            type="range"
            id="speed-slider"
            min="5"
            max="150"
            step="1"
            value="32"
          />
        </div>
        <p class="setting-hint">Space: play/pause · &minus; / +: speed</p>
      </div>
    </aside>

    <dialog class="Drawer" id="toc-drawer" aria-label="Pātimokkha Sections">
      <div class="Drawer-scroller">
        <nav class="Drawer-sheet" aria-label="Section navigation">
          <div class="Drawer-head">
            <h2 class="Drawer-title">Bhikkhupātimokkha</h2>
            <button
              class="Drawer-close"
              id="drawer-close"
              type="button"
              aria-label="Close sections"
              autofocus
            >
              &times;
            </button>
          </div>
          <ul class="Drawer-list" id="toc-list">
            __TOC_ITEMS__
          </ul>
        </nav>
      </div>
    </dialog>

    <main class="reader" id="reader">
      <details class="recite-note" id="recite-note">
        <summary>Note &amp; Source / Lưu ý &amp; Nguồn</summary>
        <p class="recite-note-en">
          Pāḷi text from VRI (<a href="https://www.tipitaka.org/romn/cscd/vin04t.nrf0.xml" target="_blank" rel="noopener noreferrer">tipitaka.org</a>).
          All English and Vietnamese translations (downloaded from
          <a href="https://tipitakapali.org/book/vin04t.nrf/1" target="_blank" rel="noopener noreferrer">tipitakapali.org</a>,
          generated by AI via epitaka.org) are for reference only; they may contain inaccuracies and are not authoritative. You can download the latest version of this file from
          <a href="https://github.com/vpnry/patimokkha_recitation" target="_blank" rel="noopener noreferrer">github.com/vpnry/patimokkha_recitation</a>.
        </p>
        <p class="recite-note-vi">
          Văn bản Pāḷi từ VRI (<a href="https://www.tipitaka.org/romn/cscd/vin04t.nrf0.xml" target="_blank" rel="noopener noreferrer">tipitaka.org</a>).
          Tất cả các bản dịch tiếng Anh và tiếng Việt (tải về từ
          <a href="https://tipitakapali.org/book/vin04t.nrf/1" target="_blank" rel="noopener noreferrer">tipitakapali.org</a>,
          tạo bởi AI qua epitaka.org) chỉ nhằm mục đích tham khảo; có thể có sai sót và không phải bản dịch chuẩn mực. Bạn có thể tải phiên bản mới nhất của tập tin này tại
          <a href="https://github.com/vpnry/patimokkha_recitation" target="_blank" rel="noopener noreferrer">github.com/vpnry/patimokkha_recitation</a>.
        </p>
      </details>
      __ENTRIES__
    </main>

    <div class="scroll-pill" role="region" aria-label="Auto-scroll controls">
      <button
        class="pill-step"
        id="scroll-slower"
        type="button"
        aria-label="Decrease scroll speed"
        title="Slower (-)"
      >
        &minus;
      </button>
      <button
        class="pill-play"
        id="scroll-toggle"
        type="button"
        aria-pressed="false"
        aria-label="Start auto-scroll"
        title="Auto-scroll (Space)"
      >
        <svg class="icon-play" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M8 5v14l11-7z" />
        </svg>
        <svg class="icon-pause" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z" />
        </svg>
        <span id="scroll-speed-val">32 px/s</span>
      </button>
      <button
        class="pill-step"
        id="scroll-faster"
        type="button"
        aria-label="Increase scroll speed"
        title="Faster (+)"
      >
        +
      </button>
    </div>

    <script>
      /**
 * https://github.com/Path-Nirvana-Foundation/pali-script-converter
 
 * Copyright Path Nirvana 2018
 * The code and character mapping defined in this file can not be used for any commercial purposes.
 * Permission from the auther is required for all other purposes.
 */

      const CVT = (function () {
        return (() => {
          "use strict";
          var e = {
              384: (e, r, n) => {
                var a, t, o, l, c;
                function u(e, r) {
                  for (var n = 0; n < r.length; n++) {
                    var a = r[n];
                    ((a.enumerable = a.enumerable || !1),
                      (a.configurable = !0),
                      "value" in a && (a.writable = !0),
                      Object.defineProperty(e, a.key, a));
                  }
                }
                function i(e, r) {
                  var n;
                  if (
                    "undefined" == typeof Symbol ||
                    null == e[Symbol.iterator]
                  ) {
                    if (
                      Array.isArray(e) ||
                      (n = (function (e, r) {
                        if (e) {
                          if ("string" == typeof e) return g(e, r);
                          var n = Object.prototype.toString
                            .call(e)
                            .slice(8, -1);
                          return (
                            "Object" === n &&
                              e.constructor &&
                              (n = e.constructor.name),
                            "Map" === n || "Set" === n
                              ? Array.from(e)
                              : "Arguments" === n ||
                                  /^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(
                                    n,
                                  )
                                ? g(e, r)
                                : void 0
                          );
                        }
                      })(e)) ||
                      (r && e && "number" == typeof e.length)
                    ) {
                      n && (e = n);
                      var a = 0;
                      return function () {
                        return a >= e.length
                          ? { done: !0 }
                          : { done: !1, value: e[a++] };
                      };
                    }
                    throw new TypeError(
                      "Invalid attempt to iterate non-iterable instance.\nIn order to be iterable, non-array objects must have a [Symbol.iterator]() method.",
                    );
                  }
                  return (n = e[Symbol.iterator]()).next.bind(n);
                }
                function g(e, r) {
                  (null == r || r > e.length) && (r = e.length);
                  for (var n = 0, a = new Array(r); n < r; n++) a[n] = e[n];
                  return a;
                }
                n.d(r, { default: () => k });
                var p = Object.freeze({
                    SI: "Sinh",
                    HI: "Deva",
                    RO: "Latn",
                    THAI: "Thai",
                    LAOS: "Laoo",
                    MY: "Mymr",
                    KM: "Khmr",
                    BENG: "Beng",
                    GURM: "Guru",
                    THAM: "Lana",
                    GUJA: "Gujr",
                    TELU: "Telu",
                    KANN: "Knda",
                    MALA: "Mlym",
                    BRAH: "Brah",
                    TIBT: "Tibt",
                    CYRL: "Cyrl",
                  }),
                  f = new Map([
                    [
                      p.SI,
                      [
                        "Sinhala",
                        "සිංහල",
                        [[3456, 3583]],
                        { f: "sl_flag.png", locale: "si", localeName: "සිංහල" },
                      ],
                    ],
                    [
                      p.HI,
                      [
                        "Devanagari",
                        "नागरी",
                        [[2304, 2431]],
                        {
                          f: "in_flag.png",
                          locale: "hi",
                          localeName: "हिन्दी",
                        },
                      ],
                    ],
                    [
                      p.RO,
                      [
                        "Roman",
                        "Roman",
                        [
                          [0, 383],
                          [7680, 7935],
                        ],
                        {
                          f: "uk_flag.png",
                          locale: "en",
                          localeName: "English",
                        },
                      ],
                    ],
                    [
                      p.THAI,
                      [
                        "Thai",
                        "ไทย",
                        [[3584, 3711], 63247, 63232],
                        { f: "th_flag.png", locale: "th", localeName: "ไทย" },
                      ],
                    ],
                    [
                      p.LAOS,
                      [
                        "Laos",
                        "ລາວ",
                        [[3712, 3839]],
                        { f: "laos_flag.png", locale: "lo", localeName: "ລາວ" },
                      ],
                    ],
                    [
                      p.MY,
                      [
                        "Myanmar",
                        "ဗမာစာ",
                        [[4096, 4223]],
                        { f: "my_flag.png", locale: "my", localeName: "ဗမာစာ" },
                      ],
                    ],
                    [
                      p.KM,
                      [
                        "Khmer",
                        "ភាសាខ្មែរ",
                        [[6016, 6143]],
                        {
                          f: "kh_flag.png",
                          locale: "km",
                          localeName: "ភាសាខ្មែរ",
                        },
                      ],
                    ],
                    [
                      p.BENG,
                      [
                        "Bengali",
                        "বাংলা",
                        [[2432, 2559]],
                        {
                          f: "bangla_flag.png",
                          locale: "bn",
                          localeName: "বাংলা",
                          g: "indian",
                        },
                      ],
                    ],
                    [
                      p.GURM,
                      [
                        "Gurmukhi",
                        "ਗੁਰਮੁਖੀ",
                        [[2560, 2687]],
                        { locale: "pa", localeName: "ਪੰਜਾਬੀ", g: "indian" },
                      ],
                    ],
                    [
                      p.GUJA,
                      [
                        "Gujarati",
                        "ગુજરાતી",
                        [[2688, 2815]],
                        { locale: "gu", localeName: "ગુજરાતી", g: "indian" },
                      ],
                    ],
                    [
                      p.TELU,
                      [
                        "Telugu",
                        "తెలుగు",
                        [[3072, 3199]],
                        { locale: "te", localeName: "తెలుగు", g: "indian" },
                      ],
                    ],
                    [
                      p.KANN,
                      [
                        "Kannada",
                        "ಕನ್ನಡ",
                        [[3200, 3327]],
                        { locale: "kn", localeName: "ಕನ್ನಡ", g: "indian" },
                      ],
                    ],
                    [
                      p.MALA,
                      [
                        "Malayalam",
                        "മലയാളം",
                        [[3328, 3455]],
                        { locale: "ml", localeName: "മലയാളം", g: "indian" },
                      ],
                    ],
                    [
                      p.THAM,
                      [
                        "Tai Tham",
                        "Tai Tham LN",
                        [[6688, 6831]],
                        {
                          locale: "th",
                          localeName: "ไทย (Lanna)",
                          c: "beta-script",
                          g: "other",
                        },
                      ],
                    ],
                    [
                      p.BRAH,
                      [
                        "Brahmi",
                        "Brāhmī",
                        [
                          [55300, 55300],
                          [56320, 56447],
                        ],
                        {
                          locale: "hi",
                          localeName: "हिन्दी (Brah)",
                          g: "other",
                        },
                      ],
                    ],
                    [
                      p.TIBT,
                      [
                        "Tibetan",
                        "བོད་སྐད།",
                        [[3840, 4095]],
                        {
                          f: "tibet_flag.png",
                          c: "larger",
                          locale: "bo",
                          localeName: "བོད་སྐད།",
                          g: "other",
                        },
                      ],
                    ],
                    [
                      p.CYRL,
                      [
                        "Cyrillic",
                        "кириллица",
                        [
                          [1024, 1279],
                          [768, 879],
                        ],
                        {
                          f: "russia_flag.png",
                          locale: "ru",
                          localeName: "ру́сский",
                          g: "other",
                        },
                      ],
                    ],
                  ]);
                function h(e) {
                  for (var r, n = i(f); !(r = n()).done; )
                    for (
                      var a, t = r.value, o = i(t[1][2]);
                      !(a = o()).done;
                    ) {
                      var l = a.value;
                      if (Array.isArray(l) && e >= l[0] && e <= l[1])
                        return t[0];
                      if (Number.isInteger(l) && e === l) return t[0];
                    }
                  return -1;
                }
                var v =
                    (((a = {})[p.SI] = 0),
                    (a[p.HI] = 1),
                    (a[p.RO] = 2),
                    (a[p.THAI] = 3),
                    (a[p.LAOS] = 4),
                    (a[p.MY] = 5),
                    (a[p.KM] = 6),
                    (a[p.BENG] = 7),
                    (a[p.GURM] = 8),
                    (a[p.THAM] = 9),
                    (a[p.GUJA] = 10),
                    (a[p.TELU] = 11),
                    (a[p.KANN] = 12),
                    (a[p.MALA] = 13),
                    (a[p.BRAH] = 14),
                    (a[p.TIBT] = 15),
                    (a[p.CYRL] = 16),
                    a),
                  s = [
                    [
                      "අ",
                      "अ",
                      "a",
                      "อ",
                      "ອ",
                      "အ",
                      "អ",
                      "অ",
                      "ਅ",
                      "ᩋ",
                      "અ",
                      "అ",
                      "ಅ",
                      "അ",
                      "𑀅",
                      "ཨ",
                      "а",
                    ],
                    [
                      "ආ",
                      "आ",
                      "ā",
                      "อา",
                      "ອາ",
                      "အာ",
                      "អា",
                      "আ",
                      "ਆ",
                      "ᩌ",
                      "આ",
                      "ఆ",
                      "ಆ",
                      "ആ",
                      "𑀆",
                      "ཨཱ",
                      "а̄",
                    ],
                    [
                      "ඉ",
                      "इ",
                      "i",
                      "อิ",
                      "ອິ",
                      "ဣ",
                      "ឥ",
                      "ই",
                      "ਇ",
                      "ᩍ",
                      "ઇ",
                      "ఇ",
                      "ಇ",
                      "ഇ",
                      "𑀇",
                      "ཨི",
                      "и",
                    ],
                    [
                      "ඊ",
                      "ई",
                      "ī",
                      "อี",
                      "ອີ",
                      "ဤ",
                      "ឦ",
                      "ঈ",
                      "ਈ",
                      "ᩎ",
                      "ઈ",
                      "ఈ",
                      "ಈ",
                      "ഈ",
                      "𑀈",
                      "ཨཱི",
                      "ӣ",
                    ],
                    [
                      "උ",
                      "उ",
                      "u",
                      "อุ",
                      "ອຸ",
                      "ဥ",
                      "ឧ",
                      "উ",
                      "ਉ",
                      "ᩏ",
                      "ઉ",
                      "ఉ",
                      "ಉ",
                      "ഉ",
                      "𑀉",
                      "ཨུ",
                      "у",
                    ],
                    [
                      "ඌ",
                      "ऊ",
                      "ū",
                      "อู",
                      "ອູ",
                      "ဦ",
                      "ឩ",
                      "ঊ",
                      "ਊ",
                      "ᩐ",
                      "ઊ",
                      "ఊ",
                      "ಊ",
                      "ഊ",
                      "𑀊",
                      "ཨཱུ",
                      "ӯ",
                    ],
                    [
                      "එ",
                      "ए",
                      "e",
                      "อเ",
                      "ອເ",
                      "ဧ",
                      "ឯ",
                      "এ",
                      "ਏ",
                      "ᩑ",
                      "એ",
                      "ఏ",
                      "ಏ",
                      "ഏ",
                      "𑀏",
                      "ཨེ",
                      "е",
                    ],
                    [
                      "ඔ",
                      "ओ",
                      "o",
                      "อโ",
                      "ອໂ",
                      "ဩ",
                      "ឱ",
                      "ও",
                      "ਓ",
                      "ᩒ",
                      "ઓ",
                      "ఓ",
                      "ಓ",
                      "ഓ",
                      "𑀑",
                      "ཨོ",
                      "о",
                    ],
                    [
                      "ං",
                      "ं",
                      "ṃ",
                      "ํ",
                      "ໍ",
                      "ံ",
                      "ំ",
                      "ং",
                      "ਂ",
                      "ᩴ",
                      "ં",
                      "ం",
                      "ಂ",
                      "ം",
                      "𑀁",
                      "ཾ",
                      "м̣",
                    ],
                    [
                      "ඃ",
                      "ः",
                      "ḥ",
                      "ะ",
                      "ະ",
                      "း",
                      "ះ",
                      "ঃ",
                      "ਃ",
                      "ᩡ",
                      "ઃ",
                      "ః",
                      "ಃ",
                      "ഃ",
                      "𑀂",
                      "ཿ",
                      "х̣",
                    ],
                    [
                      "්",
                      "्",
                      "",
                      "ฺ",
                      "຺",
                      "္",
                      "្",
                      "্",
                      "੍",
                      "᩠",
                      "્",
                      "్",
                      "್",
                      "്",
                      "𑁆",
                      "྄",
                      "",
                    ],
                    [
                      "0",
                      "०",
                      "0",
                      "๐",
                      "໐",
                      "၀",
                      "០",
                      "০",
                      "੦",
                      "᪐",
                      "૦",
                      "౦",
                      "೦",
                      "൦",
                      "𑁦",
                      "༠",
                      "0",
                    ],
                    [
                      "1",
                      "१",
                      "1",
                      "๑",
                      "໑",
                      "၁",
                      "១",
                      "১",
                      "੧",
                      "᪑",
                      "૧",
                      "౧",
                      "೧",
                      "൧",
                      "𑁧",
                      "༡",
                      "1",
                    ],
                    [
                      "2",
                      "२",
                      "2",
                      "๒",
                      "໒",
                      "၂",
                      "២",
                      "২",
                      "੨",
                      "᪒",
                      "૨",
                      "౨",
                      "೨",
                      "൨",
                      "𑁨",
                      "༢",
                      "2",
                    ],
                    [
                      "3",
                      "३",
                      "3",
                      "๓",
                      "໓",
                      "၃",
                      "៣",
                      "৩",
                      "੩",
                      "᪓",
                      "૩",
                      "౩",
                      "೩",
                      "൩",
                      "𑁩",
                      "༣",
                      "3",
                    ],
                    [
                      "4",
                      "४",
                      "4",
                      "๔",
                      "໔",
                      "၄",
                      "៤",
                      "৪",
                      "੪",
                      "᪔",
                      "૪",
                      "౪",
                      "೪",
                      "൪",
                      "𑁪",
                      "༤",
                      "4",
                    ],
                    [
                      "5",
                      "५",
                      "5",
                      "๕",
                      "໕",
                      "၅",
                      "៥",
                      "৫",
                      "੫",
                      "᪕",
                      "૫",
                      "౫",
                      "೫",
                      "൫",
                      "𑁫",
                      "༥",
                      "5",
                    ],
                    [
                      "6",
                      "६",
                      "6",
                      "๖",
                      "໖",
                      "၆",
                      "៦",
                      "৬",
                      "੬",
                      "᪖",
                      "૬",
                      "౬",
                      "೬",
                      "൬",
                      "𑁬",
                      "༦",
                      "6",
                    ],
                    [
                      "7",
                      "७",
                      "7",
                      "๗",
                      "໗",
                      "၇",
                      "៧",
                      "৭",
                      "੭",
                      "᪗",
                      "૭",
                      "౭",
                      "೭",
                      "൭",
                      "𑁭",
                      "༧",
                      "7",
                    ],
                    [
                      "8",
                      "८",
                      "8",
                      "๘",
                      "໘",
                      "၈",
                      "៨",
                      "৮",
                      "੮",
                      "᪘",
                      "૮",
                      "౮",
                      "೮",
                      "൮",
                      "𑁮",
                      "༨",
                      "8",
                    ],
                    [
                      "9",
                      "९",
                      "9",
                      "๙",
                      "໙",
                      "၉",
                      "៩",
                      "৯",
                      "੯",
                      "᪙",
                      "૯",
                      "౯",
                      "೯",
                      "൯",
                      "𑁯",
                      "༩",
                      "9",
                    ],
                  ],
                  m = [
                    [
                      "ක",
                      "क",
                      "k",
                      "ก",
                      "ກ",
                      "က",
                      "ក",
                      "ক",
                      "ਕ",
                      "ᨠ",
                      "ક",
                      "క",
                      "ಕ",
                      "ക",
                      "𑀓",
                      "ཀ",
                      "к",
                    ],
                    [
                      "ඛ",
                      "ख",
                      "kh",
                      "ข",
                      "ຂ",
                      "ခ",
                      "ខ",
                      "খ",
                      "ਖ",
                      "ᨡ",
                      "ખ",
                      "ఖ",
                      "ಖ",
                      "ഖ",
                      "𑀔",
                      "ཁ",
                      "кх",
                    ],
                    [
                      "ග",
                      "ग",
                      "g",
                      "ค",
                      "ຄ",
                      "ဂ",
                      "គ",
                      "গ",
                      "ਗ",
                      "ᨣ",
                      "ગ",
                      "గ",
                      "ಗ",
                      "ഗ",
                      "𑀕",
                      "ག",
                      "г",
                    ],
                    [
                      "ඝ",
                      "घ",
                      "gh",
                      "ฆ",
                      "ຆ",
                      "ဃ",
                      "ឃ",
                      "ঘ",
                      "ਘ",
                      "ᨥ",
                      "ઘ",
                      "ఘ",
                      "ಘ",
                      "ഘ",
                      "𑀖",
                      "གྷ",
                      "гх",
                    ],
                    [
                      "ඞ",
                      "ङ",
                      "ṅ",
                      "ง",
                      "ງ",
                      "င",
                      "ង",
                      "ঙ",
                      "ਙ",
                      "ᨦ",
                      "ઙ",
                      "ఙ",
                      "ಙ",
                      "ങ",
                      "𑀗",
                      "ང",
                      "н̇",
                    ],
                    [
                      "ච",
                      "च",
                      "c",
                      "จ",
                      "ຈ",
                      "စ",
                      "ច",
                      "চ",
                      "ਚ",
                      "ᨧ",
                      "ચ",
                      "చ",
                      "ಚ",
                      "ച",
                      "𑀘",
                      "ཙ",
                      "ч",
                    ],
                    [
                      "ඡ",
                      "छ",
                      "ch",
                      "ฉ",
                      "ຉ",
                      "ဆ",
                      "ឆ",
                      "ছ",
                      "ਛ",
                      "ᨨ",
                      "છ",
                      "ఛ",
                      "ಛ",
                      "ഛ",
                      "𑀙",
                      "ཚ",
                      "чх",
                    ],
                    [
                      "ජ",
                      "ज",
                      "j",
                      "ช",
                      "ຊ",
                      "ဇ",
                      "ជ",
                      "জ",
                      "ਜ",
                      "ᨩ",
                      "જ",
                      "జ",
                      "ಜ",
                      "ജ",
                      "𑀚",
                      "ཛ",
                      "дж",
                    ],
                    [
                      "ඣ",
                      "झ",
                      "jh",
                      "ฌ",
                      "ຌ",
                      "ဈ",
                      "ឈ",
                      "ঝ",
                      "ਝ",
                      "ᨫ",
                      "ઝ",
                      "ఝ",
                      "ಝ",
                      "ഝ",
                      "𑀛",
                      "ཛྷ",
                      "джх",
                    ],
                    [
                      "ඤ",
                      "ञ",
                      "ñ",
                      "ญ",
                      "ຎ",
                      "ဉ",
                      "ញ",
                      "ঞ",
                      "ਞ",
                      "ᨬ",
                      "ઞ",
                      "ఞ",
                      "ಞ",
                      "ഞ",
                      "𑀜",
                      "ཉ",
                      "н̃",
                    ],
                    [
                      "ට",
                      "ट",
                      "ṭ",
                      "ฏ",
                      "ຏ",
                      "ဋ",
                      "ដ",
                      "ট",
                      "ਟ",
                      "ᨭ",
                      "ટ",
                      "ట",
                      "ಟ",
                      "ട",
                      "𑀝",
                      "ཊ",
                      "т̣",
                    ],
                    [
                      "ඨ",
                      "ठ",
                      "ṭh",
                      "ฐ",
                      "ຐ",
                      "ဌ",
                      "ឋ",
                      "ঠ",
                      "ਠ",
                      "ᨮ",
                      "ઠ",
                      "ఠ",
                      "ಠ",
                      "ഠ",
                      "𑀞",
                      "ཋ",
                      "т̣х",
                    ],
                    [
                      "ඩ",
                      "ड",
                      "ḍ",
                      "ฑ",
                      "ຑ",
                      "ဍ",
                      "ឌ",
                      "ড",
                      "ਡ",
                      "ᨯ",
                      "ડ",
                      "డ",
                      "ಡ",
                      "ഡ",
                      "𑀟",
                      "ཌ",
                      "д̣",
                    ],
                    [
                      "ඪ",
                      "ढ",
                      "ḍh",
                      "ฒ",
                      "ຒ",
                      "ဎ",
                      "ឍ",
                      "ঢ",
                      "ਢ",
                      "ᨰ",
                      "ઢ",
                      "ఢ",
                      "ಢ",
                      "ഢ",
                      "𑀠",
                      "ཌྷ",
                      "д̣х",
                    ],
                    [
                      "ණ",
                      "ण",
                      "ṇ",
                      "ณ",
                      "ຓ",
                      "ဏ",
                      "ណ",
                      "ণ",
                      "ਣ",
                      "ᨱ",
                      "ણ",
                      "ణ",
                      "ಣ",
                      "ണ",
                      "𑀡",
                      "ཎ",
                      "н̣",
                    ],
                    [
                      "ත",
                      "त",
                      "t",
                      "ต",
                      "ຕ",
                      "တ",
                      "ត",
                      "ত",
                      "ਤ",
                      "ᨲ",
                      "ત",
                      "త",
                      "ತ",
                      "ത",
                      "𑀢",
                      "ཏ",
                      "т",
                    ],
                    [
                      "ථ",
                      "थ",
                      "th",
                      "ถ",
                      "ຖ",
                      "ထ",
                      "ថ",
                      "থ",
                      "ਥ",
                      "ᨳ",
                      "થ",
                      "థ",
                      "ಥ",
                      "ഥ",
                      "𑀣",
                      "ཐ",
                      "тх",
                    ],
                    [
                      "ද",
                      "द",
                      "d",
                      "ท",
                      "ທ",
                      "ဒ",
                      "ទ",
                      "দ",
                      "ਦ",
                      "ᨴ",
                      "દ",
                      "ద",
                      "ದ",
                      "ദ",
                      "𑀤",
                      "ད",
                      "д",
                    ],
                    [
                      "ධ",
                      "ध",
                      "dh",
                      "ธ",
                      "ຘ",
                      "ဓ",
                      "ធ",
                      "ধ",
                      "ਧ",
                      "ᨵ",
                      "ધ",
                      "ధ",
                      "ಧ",
                      "ധ",
                      "𑀥",
                      "དྷ",
                      "дх",
                    ],
                    [
                      "න",
                      "न",
                      "n",
                      "น",
                      "ນ",
                      "န",
                      "ន",
                      "ন",
                      "ਨ",
                      "ᨶ",
                      "ન",
                      "న",
                      "ನ",
                      "ന",
                      "𑀦",
                      "ན",
                      "н",
                    ],
                    [
                      "ප",
                      "प",
                      "p",
                      "ป",
                      "ປ",
                      "ပ",
                      "ប",
                      "প",
                      "ਪ",
                      "ᨸ",
                      "પ",
                      "ప",
                      "ಪ",
                      "പ",
                      "𑀧",
                      "པ",
                      "п",
                    ],
                    [
                      "ඵ",
                      "फ",
                      "ph",
                      "ผ",
                      "ຜ",
                      "ဖ",
                      "ផ",
                      "ফ",
                      "ਫ",
                      "ᨹ",
                      "ફ",
                      "ఫ",
                      "ಫ",
                      "ഫ",
                      "𑀨",
                      "ཕ",
                      "пх",
                    ],
                    [
                      "බ",
                      "ब",
                      "b",
                      "พ",
                      "ພ",
                      "ဗ",
                      "ព",
                      "ব",
                      "ਬ",
                      "ᨻ",
                      "બ",
                      "బ",
                      "ಬ",
                      "ബ",
                      "𑀩",
                      "བ",
                      "б",
                    ],
                    [
                      "භ",
                      "भ",
                      "bh",
                      "ภ",
                      "ຠ",
                      "ဘ",
                      "ភ",
                      "ভ",
                      "ਭ",
                      "ᨽ",
                      "ભ",
                      "భ",
                      "ಭ",
                      "ഭ",
                      "𑀪",
                      "བྷ",
                      "бх",
                    ],
                    [
                      "ම",
                      "म",
                      "m",
                      "ม",
                      "ມ",
                      "မ",
                      "ម",
                      "ম",
                      "ਮ",
                      "ᨾ",
                      "મ",
                      "మ",
                      "ಮ",
                      "മ",
                      "𑀫",
                      "མ",
                      "м",
                    ],
                    [
                      "ය",
                      "य",
                      "y",
                      "ย",
                      "ຍ",
                      "ယ",
                      "យ",
                      "য",
                      "ਯ",
                      "ᨿ",
                      "ય",
                      "య",
                      "ಯ",
                      "യ",
                      "𑀬",
                      "ཡ",
                      "й",
                    ],
                    [
                      "ර",
                      "र",
                      "r",
                      "ร",
                      "ຣ",
                      "ရ",
                      "រ",
                      "র",
                      "ਰ",
                      "ᩁ",
                      "ર",
                      "ర",
                      "ರ",
                      "ര",
                      "𑀭",
                      "ར",
                      "р",
                    ],
                    [
                      "ල",
                      "ल",
                      "l",
                      "ล",
                      "ລ",
                      "လ",
                      "ល",
                      "ল",
                      "ਲ",
                      "ᩃ",
                      "લ",
                      "ల",
                      "ಲ",
                      "ല",
                      "𑀮",
                      "ལ",
                      "л",
                    ],
                    [
                      "ළ",
                      "ळ",
                      "ḷ",
                      "ฬ",
                      "ຬ",
                      "ဠ",
                      "ឡ",
                      "ল়",
                      "ਲ਼",
                      "ᩊ",
                      "ળ",
                      "ళ",
                      "ಳ",
                      "ള",
                      "𑀴",
                      "ལ༹",
                      "л̣",
                    ],
                    [
                      "ව",
                      "व",
                      "v",
                      "ว",
                      "ວ",
                      "ဝ",
                      "វ",
                      "ৰ",
                      "ਵ",
                      "ᩅ",
                      "વ",
                      "వ",
                      "ವ",
                      "വ",
                      "𑀯",
                      "ཝ",
                      "в",
                    ],
                    [
                      "ස",
                      "स",
                      "s",
                      "ส",
                      "ສ",
                      "သ",
                      "ស",
                      "স",
                      "ਸ",
                      "ᩈ",
                      "સ",
                      "స",
                      "ಸ",
                      "സ",
                      "𑀲",
                      "ས",
                      "с",
                    ],
                    [
                      "හ",
                      "ह",
                      "h",
                      "ห",
                      "ຫ",
                      "ဟ",
                      "ហ",
                      "হ",
                      "ਹ",
                      "ᩉ",
                      "હ",
                      "హ",
                      "ಹ",
                      "ഹ",
                      "𑀳",
                      "ཧ",
                      "х",
                    ],
                  ],
                  A = [
                    [
                      "ා",
                      "ा",
                      "ā",
                      "า",
                      "າ",
                      "ာ",
                      "ា",
                      "া",
                      "ਾ",
                      "ᩣ",
                      "ા",
                      "ా",
                      "ಾ",
                      "ാ",
                      "𑀸",
                      "ཱ",
                      "а̄",
                    ],
                    [
                      "ි",
                      "ि",
                      "i",
                      "ิ",
                      "ິ",
                      "ိ",
                      "ិ",
                      "ি",
                      "ਿ",
                      "ᩥ",
                      "િ",
                      "ి",
                      "ಿ",
                      "ി",
                      "𑀺",
                      "ི",
                      "и",
                    ],
                    [
                      "ී",
                      "ी",
                      "ī",
                      "ี",
                      "ີ",
                      "ီ",
                      "ី",
                      "ী",
                      "ੀ",
                      "ᩦ",
                      "ી",
                      "ీ",
                      "ೀ",
                      "ീ",
                      "𑀻",
                      "ཱི",
                      "ӣ",
                    ],
                    [
                      "ු",
                      "ु",
                      "u",
                      "ุ",
                      "ຸ",
                      "ု",
                      "ុ",
                      "ু",
                      "ੁ",
                      "ᩩ",
                      "ુ",
                      "ు",
                      "ು",
                      "ു",
                      "𑀼",
                      "ུ",
                      "у",
                    ],
                    [
                      "ූ",
                      "ू",
                      "ū",
                      "ู",
                      "ູ",
                      "ူ",
                      "ូ",
                      "ূ",
                      "ੂ",
                      "ᩪ",
                      "ૂ",
                      "ూ",
                      "ೂ",
                      "ൂ",
                      "𑀽",
                      "ཱུ",
                      "ӯ",
                    ],
                    [
                      "ෙ",
                      "े",
                      "e",
                      "เ",
                      "ເ",
                      "ေ",
                      "េ",
                      "ে",
                      "ੇ",
                      "ᩮ",
                      "ે",
                      "ే",
                      "ೇ",
                      "േ",
                      "𑁂",
                      "ེ",
                      "е",
                    ],
                    [
                      "ො",
                      "ो",
                      "o",
                      "โ",
                      "ໂ",
                      "ော",
                      "ោ",
                      "ো",
                      "ੋ",
                      "ᩮᩣ",
                      "ો",
                      "ో",
                      "ೋ",
                      "ോ",
                      "𑁄",
                      "ོ",
                      "о",
                    ],
                  ];
                function d(e, r, n) {
                  void 0 === n && (n = "");
                  var a = e;
                  return (
                    "cen" === n
                      ? (a = a.replace(/॥/g, ""))
                      : n.startsWith("ga") &&
                        (a = (a = a.replace(/।/g, ";")).replace(/॥/g, ".")),
                    (a = (a = (a = a.replace(/॰…/g, "…")).replace(
                      /॰/g,
                      "·",
                    )).replace(/[।॥]/g, ".")).replace(/\s([\s,!;\?\.])/g, "$1")
                  );
                }
                function y(e, r, n) {
                  if ((void 0 === n && (n = ""), r === p.THAI))
                    return e.replace(/([ก-ฮ])([เโ])/g, "$2$1");
                  if (r === p.LAOS) return e.replace(/([ກ-ຮ])([ເໂ])/g, "$2$1");
                  throw new Error(
                    "Unsupported script " + r + " for swap_e_o method.",
                  );
                }
                function S(e, r) {
                  if (r === p.THAI) return e.replace(/([เโ])([ก-ฮ])/g, "$2$1");
                  if (r === p.LAOS) return e.replace(/([ເໂ])([ກ-ຮ])/g, "$2$1");
                  throw new Error(
                    "Unsupported script " + r + " for un_swap_e_o method.",
                  );
                }
                function T(e) {
                  return e.replace(/\u200C|\u200D/g, "");
                }
                var b = [],
                  I =
                    (((t = {})[p.SI] = [
                      function (e, r, n) {
                        return (
                          void 0 === n && (n = ""),
                          e.replace(/\u0DCA([\u0DBA\u0DBB])/g, "\u0DCA\u200D$1")
                        );
                      },
                      d,
                    ]),
                    (t[p.RO] = [d]),
                    (t[p.THAI] = [
                      y,
                      function (e, r) {
                        return e
                          .replace(/\u0E34\u0E4D/g, "ึ")
                          .replace(/ญ/g, "")
                          .replace(/ฐ/g, "");
                      },
                      d,
                    ]),
                    (t[p.LAOS] = [y, d]),
                    (t[p.MY] = [
                      function (e, r, n) {
                        void 0 === n && (n = "");
                        return e
                          .replace(/[,;]/g, "၊")
                          .replace(/[\u0964\u0965]+/g, "။") /*pnry modified*/
                          .replace(/\./g, "။")
                          .replace(/ဉ\u1039ဉ/g, "ည")
                          .replace(/သ\u1039သ/g, "ဿ")
                          .replace(/င္([က-ဠ])/g, "င်္$1")
                          .replace(/္ယ/g, "ျ")
                          .replace(/္ရ/g, "ြ")
                          .replace(/္ဝ/g, "ွ")
                          .replace(/္ဟ/g, "ှ")
                          .replace(/([ခဂငဒပဝ]ေ?)\u102c/g, "$1ါ")
                          .replace(/(က္ခ|န္ဒ|ပ္ပ|မ္ပ)(ေ?)\u102b/g, "$1$2ာ")
                          .replace(/(ဒ္ဓ|ဒွ)(ေ?)\u102c/g, "$1ါ");
                      },
                      d,
                    ]),
                    (t[p.KM] = [d]),
                    (t[p.THAM] = [
                      function (e) {
                        return e
                          .replace(/\u1A60\u1A41/g, "ᩕ")
                          .replace(/\u1A48\u1A60\u1A48/g, "ᩔ")
                          .replace(/।/g, "᪨")
                          .replace(/॥/g, "᪩");
                      },
                    ]),
                    (t[p.GUJA] = [d]),
                    (t[p.TELU] = [d]),
                    (t[p.MALA] = [d]),
                    (t[p.BRAH] = [
                      function (e) {
                        return e
                          .replace(/।/g, "𑁇")
                          .replace(/॥/g, "𑁈")
                          .replace(/–/g, "𑁋");
                      },
                      d,
                    ]),
                    (t[p.TIBT] = [
                      function (e) {
                        var r = e;
                        r = (r = r.replace(/।/g, "།")).replace(/॥/g, "༎");
                        for (var n = 0; n <= 39; n += 1)
                          r = r.replace(
                            new RegExp(
                              String.fromCharCode(3972, 3904 + n),
                              "g",
                            ),
                            String.fromCharCode(3984 + n),
                          );
                        return (r = (r = (r = (r = r.replace(
                          /\u0F61\u0FB1/g,
                          "ཡྻ",
                        )).replace(/\u0F5D\u0FAD/g, "ཝྺ")).replace(
                          /\u0F5B\u0FAC/g,
                          "ཛ྄ཛྷ",
                        )).replace(/\u0F61\u0FB7/g, "ཡ྄ཧ")).replace(
                          /\u0F5D\u0FB7/g,
                          "ཝ྄ཧ",
                        );
                      },
                    ]),
                    (t[p.CYRL] = [d]),
                    t),
                  L = [],
                  N =
                    (((o = {})[p.SI] = [
                      T,
                      function (e) {
                        return e
                          .replace(/ඒ/g, "එ")
                          .replace(/ඕ/g, "ඔ")
                          .replace(/ේ/g, "ෙ")
                          .replace(/ෝ/g, "ො");
                      },
                    ]),
                    (o[p.HI] = [T]),
                    (o[p.RO] = [
                      function (e) {
                        return e.toLowerCase();
                      },
                    ]),
                    (o[p.THAI] = [
                      function (e, r) {
                        return e
                          .replace(/ฎ/g, "ฏ")
                          .replace(/\u0E36/g, "ิํ")
                          .replace(/\uF70F/g, "ญ")
                          .replace(/\uF700/g, "ฐ");
                      },
                      S,
                    ]),
                    (o[p.LAOS] = [S]),
                    (o[p.KM] = [
                      function (e, r) {
                        return e
                          .replace(/\u17B9/g, "ិំ")
                          .replace(/\u17D1/g, "្");
                      },
                    ]),
                    (o[p.MY] = [
                      function (e) {
                        return e
                          .replace(/\u102B/g, "ာ")
                          .replace(/ှ/g, "္ဟ")
                          .replace(/ွ/g, "္ဝ")
                          .replace(/ြ/g, "္ရ")
                          .replace(/ျ/g, "္ယ")
                          .replace(/\u103A/g, "")
                          .replace(/ဿ/g, "သ္သ")
                          .replace(/ည/g, "ဉ္ဉ")
                          .replace(/သံဃ/g, "သင္ဃ")
                          .replace(/၊/g, ",")
                          .replace(/။/g, ".");
                      },
                    ]),
                    (o[p.TIBT] = [
                      function (e) {
                        return e;
                      },
                    ]),
                    o);
                function M(e, r, n) {
                  void 0 === n && (n = !0);
                  var a = m.concat(s, n ? A : []),
                    t = [[], [], []];
                  return (
                    a.forEach(function (n) {
                      n[e] && t[n[e].length - 1].push([n[e], n[r]]);
                    }),
                    t
                      .filter(function (e) {
                        return e.length;
                      })
                      .map(function (e) {
                        return [e[0][0].length, new Map(e)];
                      })
                      .reverse()
                  );
                }
                function $(e, r) {
                  for (var n = [], a = 0; a < e.length; ) {
                    for (var t, o = !1, l = i(r); !(t = l()).done; ) {
                      var c = t.value,
                        u = c[0],
                        g = c[1],
                        p = e.substr(a, u);
                      if (g.has(p)) {
                        (n.push(g.get(p)), (o = !0), (a += u));
                        break;
                      }
                    }
                    o || (n.push(e.charAt(a)), (a += 1));
                  }
                  return n.join("");
                }
                function B(e, r) {
                  var n = r === p.CYRL ? "а" : "a";
                  return e
                    .replace(
                      new RegExp("([ක-ෆ])([^ා-ෟ්" + n + "])", "g"),
                      "$1" + n + "$2",
                    )
                    .replace(
                      new RegExp("([ක-ෆ])([^ා-ෟ්" + n + "])", "g"),
                      "$1" + n + "$2",
                    )
                    .replace(/([ක-ෆ])$/g, "$1" + n);
                }
                var C = {
                  අ: "",
                  ආ: "ා",
                  ඉ: "ි",
                  ඊ: "ී",
                  උ: "ු",
                  ඌ: "ූ",
                  එ: "ෙ",
                  ඔ: "ො",
                };
                function R(e, r) {
                  var n = e;
                  return (n = (n = (n = n.replace(
                    /([ක-ෆ])([^අආඉඊඋඌඑඔ\u0DCA])/g,
                    "$1්$2",
                  )).replace(/([ක-ෆ])([^අආඉඊඋඌඑඔ\u0DCA])/g, "$1්$2")).replace(
                    /([ක-ෆ])$/g,
                    "$1්",
                  )).replace(/([ක-ෆ])([අආඉඊඋඌඑඔ])/g, function (e, r, n) {
                    return r + C[n];
                  });
                }
                function E(e, r) {
                  return $(e, M(v[p.SI], v[r]));
                }
                function O(e, r) {
                  return $(e, M(v[r], v[p.SI], !1));
                }
                var w = [E],
                  F =
                    (((l = {})[p.SI] = []),
                    (l[p.RO] = [B, E]),
                    (l[p.CYRL] = [B, E]),
                    l),
                  H = [
                    function (e, r) {
                      return $(e, M(v[r], v[p.SI]));
                    },
                  ],
                  x =
                    (((c = {})[p.SI] = []),
                    (c[p.RO] = [
                      O,
                      function (e) {
                        return e.replace(/ṁ/g, "ං");
                      },
                      R,
                    ]),
                    (c[p.CYRL] = [O, R]),
                    c),
                  j = (function () {
                    function e() {
                      !(function (e, r) {
                        if (!(e instanceof r))
                          throw new TypeError(
                            "Cannot call a class as a function",
                          );
                      })(this, e);
                    }
                    var r, n;
                    return (
                      (r = e),
                      (n = [
                        {
                          key: "basicConvertFromSinh",
                          value: function (e, r) {
                            var n = e;
                            return (
                              (F[r] || w).forEach(function (e) {
                                n = e(n, r);
                              }),
                              n
                            );
                          },
                        },
                        {
                          key: "basicConvertToSinh",
                          value: function (e, r) {
                            var n = e;
                            return (
                              (x[r] || H).forEach(function (e) {
                                n = e(n, r);
                              }),
                              n
                            );
                          },
                        },
                        {
                          key: "beautify",
                          value: function (e, r, n) {
                            void 0 === n && (n = "");
                            var a = e;
                            return (
                              (I[r] || b).forEach(function (e) {
                                a = e(a, r, n);
                              }),
                              a
                            );
                          },
                        },
                        {
                          key: "convertFromSinh",
                          value: function (e, r) {
                            var n = e;
                            return (
                              (n = this.basicConvertFromSinh(n, r)),
                              this.beautify(n, r)
                            );
                          },
                        },
                        {
                          key: "convertToSinh",
                          value: function (e, r) {
                            var n = e;
                            return (
                              (N[r] || L).forEach(function (e) {
                                n = e(n, r);
                              }),
                              this.basicConvertToSinh(n, r)
                            );
                          },
                        },
                        {
                          key: "convertAnyToSinh",
                          value: function (e) {
                            var r = e;
                            r = T(r) + " ";
                            for (
                              var n = -1, a = "", t = "", o = 0;
                              o < r.length;
                              o += 1
                            ) {
                              var l = h(r.charCodeAt(o));
                              l !== n || o === r.length - 1
                                ? ((t += this.convertToSinh(a, n)),
                                  (n = l),
                                  (a = r.charAt(o)))
                                : (a += r.charAt(o));
                            }
                            return t;
                          },
                        },
                      ]),
                      null && u(r.prototype, null),
                      n && u(r, n),
                      e
                    );
                  })();
                const k = {
                  Script: p,
                  TextProcessor: j,
                  getScriptForCode: h,
                  PaliScriptInfo: f,
                  ScriptIndex: v,
                  convert: function (e, r, n) {
                    var a = j.convertToSinh(e, r);
                    return j.convertFromSinh(a, n);
                  },
                  convertAny: function (e, r) {
                    var n = j.convertAnyToSinh(e);
                    return j.convertFromSinh(n, r);
                  },
                  getLocaleForScript: function (e) {
                    var r;
                    return null == (r = f.get(e)) ? void 0 : r[3].locale;
                  },
                  getLocaleNameForScript: function (e) {
                    var r;
                    return null == (r = f.get(e)) ? void 0 : r[3].localeName;
                  },
                  getSupportedLocales: function () {
                    var e = Object.getOwnPropertyNames(p).map(function (e) {
                      var r;
                      return null == (r = f.get(p[e])) ? void 0 : r[3];
                    });
                    return new Set(
                      e.map(function (e) {
                        return e.locale;
                      }),
                    );
                  },
                };
              },
            },
            r = {};
          function n(a) {
            if (r[a]) return r[a].exports;
            var t = (r[a] = { exports: {} });
            return (e[a](t, t.exports, n), t.exports);
          }
          return (
            (n.d = (e, r) => {
              for (var a in r)
                n.o(r, a) &&
                  !n.o(e, a) &&
                  Object.defineProperty(e, a, { enumerable: !0, get: r[a] });
            }),
            (n.o = (e, r) => Object.prototype.hasOwnProperty.call(e, r)),
            n(384)
          );
        })().default;
      })();
    </script>
    <script>
      (function () {
        var SETTINGS_KEY = "patimokkha_recite_settings";
        var SCHEME_KEY = "patimokkha_recite_scheme";

        var root = document.documentElement;
        var metaScheme = document.querySelector('meta[name="color-scheme"]');
        var reader = document.getElementById("reader");
        var reciteNote = document.getElementById("recite-note");

        var btnToc = document.getElementById("btn-toc");
        var btnSettings = document.getElementById("btn-settings");
        var settingsPanel = document.getElementById("settings-panel");
        var settingsClose = document.getElementById("settings-close");
        var btnToggleRules = document.getElementById("btn-toggle-rules");
        var meaningButtons = document.querySelectorAll("[data-meaning-opt]");
        var alignButtons = document.querySelectorAll("[data-align-opt]");
        var scriptSelect = document.getElementById("script-select");
        var themeButtons = document.querySelectorAll("[data-theme-opt]");
        var themeAutoBtn = document.getElementById("theme-auto-btn");
        var fontSizeSlider = document.getElementById("font-size-slider");
        var fontSizeVal = document.getElementById("font-size-val");
        var fontSmaller = document.getElementById("font-smaller");
        var fontLarger = document.getElementById("font-larger");
        var speedSlider = document.getElementById("speed-slider");
        var speedSliderVal = document.getElementById("speed-slider-val");

        var scrollToggleBtn = document.getElementById("scroll-toggle");
        var scrollSlowerBtn = document.getElementById("scroll-slower");
        var scrollFasterBtn = document.getElementById("scroll-faster");
        var scrollSpeedVal = document.getElementById("scroll-speed-val");

        var drawer = document.getElementById("toc-drawer");
        var scroller = drawer.querySelector(".Drawer-scroller");
        var sheet = drawer.querySelector(".Drawer-sheet");
        var drawerCloseBtn = document.getElementById("drawer-close");
        var tocLinks = drawer.querySelectorAll(".Drawer-link");

        var VALID_SCRIPTS = {
          ro: true,
          si: true,
          hi: true,
          thai: true,
          laos: true,
          my: true,
          km: true,
          beng: true,
          gurm: true,
          tham: true,
          guja: true,
          telu: true,
          kann: true,
          mala: true,
          brah: true,
          tibt: true,
          cyrl: true
        };

        var state = {
          hideRules: true,
          meaning: "off",
          peekLang: "both",
          fontSize: 22,
          textAlign: "justify",
          script: "ro",
          scrollSpeed: 32,
          scheme: "auto"
        };

        var paliTextEntries = [];
        document
          .querySelectorAll('#reader .entry .pali, #toc-list a:not([href="#sec-0"]) .Drawer-link-pali')
          .forEach(function (el) {
            var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null, false);
            var n;
            while ((n = walker.nextNode())) {
              if (n.nodeValue.trim().length > 0) {
                paliTextEntries.push({ node: n, orig: n.nodeValue });
              }
            }
          });

        function loadState() {
          try {
            var raw = localStorage.getItem(SETTINGS_KEY);
            if (raw) {
              var s = JSON.parse(raw);
              if (typeof s.hideRules === "boolean") state.hideRules = s.hideRules;
              if (
                s.meaning === "off" ||
                s.meaning === "en" ||
                s.meaning === "vi" ||
                s.meaning === "both"
              ) {
                state.meaning = s.meaning;
              }
              if (
                s.peekLang === "en" ||
                s.peekLang === "vi" ||
                s.peekLang === "both"
              ) {
                state.peekLang = s.peekLang;
              }
              if (typeof s.fontSize === "number" && s.fontSize >= 14 && s.fontSize <= 64) {
                state.fontSize = Math.round(s.fontSize);
              }
              if (s.textAlign === "left" || s.textAlign === "justify") {
                state.textAlign = s.textAlign;
              }
              if (typeof s.script === "string" && VALID_SCRIPTS[s.script]) {
                state.script = s.script;
              }
              if (
                typeof s.scrollSpeed === "number" &&
                s.scrollSpeed >= 5 &&
                s.scrollSpeed <= 150
              ) {
                state.scrollSpeed = Math.round(s.scrollSpeed);
              }
            }
            var savedScheme = localStorage.getItem(SCHEME_KEY);
            if (savedScheme === "light" || savedScheme === "dark") {
              state.scheme = savedScheme;
            } else {
              state.scheme = "auto";
            }
          } catch (e) {}
        }

        function saveSettings() {
          try {
            localStorage.setItem(
              SETTINGS_KEY,
              JSON.stringify({
                hideRules: state.hideRules,
                meaning: state.meaning,
                peekLang: state.peekLang,
                fontSize: state.fontSize,
                textAlign: state.textAlign,
                script: state.script,
                scrollSpeed: state.scrollSpeed
              })
            );
          } catch (e) {}
        }

        function saveScheme(mode) {
          try {
            if (mode === "light" || mode === "dark") {
              localStorage.setItem(SCHEME_KEY, mode);
            } else {
              localStorage.removeItem(SCHEME_KEY);
            }
          } catch (e) {}
        }

        var darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

        function applyScheme() {
          if (state.scheme === "light" || state.scheme === "dark") {
            if (metaScheme) metaScheme.content = state.scheme;
            root.setAttribute("data-theme", state.scheme);
          } else {
            if (metaScheme) metaScheme.content = "light dark";
            root.removeAttribute("data-theme");
          }
          themeAutoBtn.textContent =
            "Auto (" + (darkQuery.matches ? "Dark" : "Light") + ")";
          themeButtons.forEach(function (btn) {
            btn.setAttribute(
              "aria-pressed",
              btn.getAttribute("data-theme-opt") === state.scheme ? "true" : "false"
            );
          });
        }

        function applyRulesVisibility() {
          root.setAttribute("data-hide-rules", state.hideRules ? "true" : "false");
          btnToggleRules.setAttribute("aria-pressed", state.hideRules ? "true" : "false");
          btnToggleRules.textContent = state.hideRules ? "Hidden" : "Shown";
        }

        function applyMeaning() {
          if (state.meaning !== "off") {
            state.peekLang = state.meaning;
            document.querySelectorAll(".entry.peek").forEach(function (el) {
              el.classList.remove("peek");
            });
          }
          root.setAttribute("data-meaning", state.meaning);
          root.setAttribute("data-peek-lang", state.peekLang);
          meaningButtons.forEach(function (btn) {
            btn.setAttribute(
              "aria-pressed",
              btn.getAttribute("data-meaning-opt") === state.meaning ? "true" : "false"
            );
          });
        }

        function applyFontSize() {
          root.style.setProperty("--font-size", state.fontSize + "px");
          fontSizeSlider.value = String(state.fontSize);
          fontSizeVal.textContent = state.fontSize + "px";
        }

        function applyTextAlign() {
          root.setAttribute("data-align", state.textAlign);
          alignButtons.forEach(function (btn) {
            btn.setAttribute(
              "aria-pressed",
              btn.getAttribute("data-align-opt") === state.textAlign ? "true" : "false"
            );
          });
        }

        function convertFromRoman(text, targetScript) {
          if (!text || targetScript === "ro" || typeof CVT === "undefined") {
            return text;
          }
          var sinh = CVT.TextProcessor.convertAnyToSinh(text);
          var targetEnum = CVT.Script[targetScript.toUpperCase()];
          if (!targetEnum) return text;
          return CVT.TextProcessor.convertFromSinh(sinh, targetEnum);
        }

        function applyScript() {
          if (scriptSelect) scriptSelect.value = state.script;
          for (var i = 0; i < paliTextEntries.length; i++) {
            var entry = paliTextEntries[i];
            entry.node.nodeValue = convertFromRoman(entry.orig, state.script);
          }
        }

        function applyScrollSpeed() {
          speedSlider.value = String(state.scrollSpeed);
          var label = state.scrollSpeed + " px/s";
          speedSliderVal.textContent = label;
          scrollSpeedVal.textContent = label;
        }

        function setFontSize(val) {
          withScrollResync(function () {
            state.fontSize = Math.max(14, Math.min(64, Math.round(val)));
            applyFontSize();
            saveSettings();
          });
        }

        function setScrollSpeed(val) {
          state.scrollSpeed = Math.max(5, Math.min(150, Math.round(val)));
          applyScrollSpeed();
          saveSettings();
          if (scrollAnim) {
            var rate = state.scrollSpeed / BASE_SPEED;
            if (typeof scrollAnim.updatePlaybackRate === "function") {
              scrollAnim.updatePlaybackRate(rate);
            } else {
              scrollAnim.playbackRate = rate;
            }
          }
        }

        // Settings panel open/close
        function openSettings() {
          settingsPanel.hidden = false;
          btnSettings.setAttribute("aria-expanded", "true");
        }
        function closeSettings() {
          if (settingsPanel.hidden) return;
          settingsPanel.hidden = true;
          btnSettings.setAttribute("aria-expanded", "false");
        }
        btnSettings.addEventListener("click", function (e) {
          e.stopPropagation();
          if (settingsPanel.hidden) openSettings();
          else closeSettings();
        });
        settingsClose.addEventListener("click", closeSettings);
        document.addEventListener("click", function (e) {
          if (
            !settingsPanel.hidden &&
            !settingsPanel.contains(e.target) &&
            !btnSettings.contains(e.target)
          ) {
            closeSettings();
          }
        });

        // Settings controls
        btnToggleRules.addEventListener("click", function () {
          withScrollResync(function () {
            state.hideRules = !state.hideRules;
            applyRulesVisibility();
            saveSettings();
          });
        });

        meaningButtons.forEach(function (btn) {
          btn.addEventListener("click", function () {
            withScrollResync(function () {
              state.meaning = btn.getAttribute("data-meaning-opt");
              applyMeaning();
              saveSettings();
            });
          });
        });

        alignButtons.forEach(function (btn) {
          btn.addEventListener("click", function () {
            withScrollResync(function () {
              state.textAlign = btn.getAttribute("data-align-opt");
              applyTextAlign();
              saveSettings();
            });
          });
        });

        if (scriptSelect) {
          scriptSelect.addEventListener("change", function () {
            var next = scriptSelect.value;
            if (!VALID_SCRIPTS[next]) return;
            withScrollResync(function () {
              state.script = next;
              applyScript();
              saveSettings();
            });
          });
        }

        themeButtons.forEach(function (btn) {
          btn.addEventListener("click", function () {
            state.scheme = btn.getAttribute("data-theme-opt");
            saveScheme(state.scheme);
            applyScheme();
          });
        });

        fontSizeSlider.addEventListener("input", function () {
          setFontSize(Number(fontSizeSlider.value));
        });
        fontSmaller.addEventListener("click", function () {
          setFontSize(state.fontSize - 2);
        });
        fontLarger.addEventListener("click", function () {
          setFontSize(state.fontSize + 2);
        });
        speedSlider.addEventListener("input", function () {
          setScrollSpeed(Number(speedSlider.value));
        });

        // System theme & multi-tab sync
        darkQuery.addEventListener("change", applyScheme);
        window.addEventListener("storage", function (e) {
          if (e.key === SCHEME_KEY) {
            state.scheme =
              e.newValue === "light" || e.newValue === "dark" ? e.newValue : "auto";
            applyScheme();
          }
        });

        // Tap-to-peek when meanings are globally Off
        reader.addEventListener("click", function (e) {
          if (state.meaning !== "off") return;
          var sel = window.getSelection();
          if (sel && sel.toString().trim().length > 0) return;
          if (e.target.closest("a, button, input")) return;
          var entry = e.target.closest(".entry");
          if (!entry) return;
          withScrollResync(function () {
            entry.classList.toggle("peek");
          });
        });

        // Auto-scroll (GPU compositor WAAPI) + Wake Lock
        var BASE_SPEED = 60;
        var isScrolling = false;
        var scrollAnim = null;
        var scrollStartY = 0;
        var scrollDist = 0;
        var scrollDuration = 0;
        var isTouching = false;
        var resumeTimer = null;
        var ignoreScrollEvents = false;
        var fallbackRafId = null;
        var fallbackLastTs = 0;
        var fallbackVirtualY = 0;
        var wakeLock = null;

        async function acquireWakeLock() {
          if (!("wakeLock" in navigator) || document.hidden) return;
          try {
            if (!wakeLock) {
              wakeLock = await navigator.wakeLock.request("screen");
              wakeLock.addEventListener("release", function () {
                wakeLock = null;
              });
            }
          } catch (e) {}
        }

        function releaseWakeLock() {
          if (wakeLock) {
            try {
              wakeLock.release();
            } catch (e) {}
            wakeLock = null;
          }
        }

        document.addEventListener("visibilitychange", function () {
          if (document.visibilityState === "visible" && isScrolling) {
            acquireWakeLock();
          }
        });

        function updateScrollButton() {
          scrollToggleBtn.setAttribute("aria-pressed", isScrolling ? "true" : "false");
          scrollToggleBtn.setAttribute(
            "aria-label",
            isScrolling ? "Pause auto-scroll" : "Start auto-scroll"
          );
        }

        function getMaxScrollY() {
          return Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
        }

        function clearResumeTimer() {
          if (resumeTimer !== null) {
            clearTimeout(resumeTimer);
            resumeTimer = null;
          }
        }

        function cancelFallbackScroll() {
          if (fallbackRafId !== null) {
            cancelAnimationFrame(fallbackRafId);
            fallbackRafId = null;
          }
          fallbackLastTs = 0;
        }

        function getLiveOffset() {
          var tf = getComputedStyle(reader).transform;
          if (tf && tf !== "none") {
            var ty = NaN;
            if (tf.indexOf("matrix3d(") === 0) {
              var parts3d = tf.slice(9, -1).split(",");
              if (parts3d.length === 16) ty = parseFloat(parts3d[13]);
            } else if (tf.indexOf("matrix(") === 0) {
              var parts2d = tf.slice(7, -1).split(",");
              if (parts2d.length === 6) ty = parseFloat(parts2d[5]);
            }
            if (isFinite(ty)) {
              return Math.max(0, Math.min(scrollDist, -ty));
            }
          }
          if (scrollAnim && scrollDuration > 0) {
            var ct = Number(scrollAnim.currentTime || 0);
            if (isFinite(ct)) {
              return Math.max(0, Math.min(scrollDist, (ct / scrollDuration) * scrollDist));
            }
          }
          return 0;
        }

        function commitAnimToScroll(preserveBrowserScroll) {
          if (!scrollAnim) {
            reader.style.transform = "";
            reader.style.willChange = "";
            return;
          }
          var liveOffset = getLiveOffset();
          var targetY = Math.min(getMaxScrollY(), Math.max(0, scrollStartY + liveOffset));
          var anim = scrollAnim;
          scrollAnim = null;
          anim.onfinish = null;
          anim.cancel();
          reader.style.transform = "";
          reader.style.willChange = "";
          if (!preserveBrowserScroll) {
            ignoreScrollEvents = true;
            window.scrollTo({ top: targetY, behavior: "instant" });
            requestAnimationFrame(function () {
              ignoreScrollEvents = false;
            });
          }
        }

        function fallbackStep(ts) {
          if (!isScrolling || scrollAnim) return;
          if (!fallbackLastTs) fallbackLastTs = ts;
          var dt = Math.min((ts - fallbackLastTs) / 1000, 0.1);
          fallbackLastTs = ts;
          if (!isTouching && !drawer.open) {
            var maxY = getMaxScrollY();
            fallbackVirtualY = Math.min(maxY, fallbackVirtualY + state.scrollSpeed * dt);
            ignoreScrollEvents = true;
            window.scrollTo({ top: fallbackVirtualY, behavior: "instant" });
            ignoreScrollEvents = false;
            if (fallbackVirtualY >= maxY - 1) {
              stopAutoScroll();
              return;
            }
          }
          fallbackRafId = requestAnimationFrame(fallbackStep);
        }

        function launchScrollAnimation() {
          if (!isScrolling || isTouching || drawer.open) return;
          commitAnimToScroll(false);
          cancelFallbackScroll();

          scrollStartY = window.scrollY;
          var maxY = getMaxScrollY();
          scrollDist = maxY - scrollStartY;
          if (scrollDist <= 1) {
            stopAutoScroll();
            return;
          }

          if (typeof reader.animate === "function") {
            scrollDuration = (scrollDist / BASE_SPEED) * 1000;
            reader.style.willChange = "transform";
            var anim = reader.animate(
              [
                { transform: "translate3d(0, 0px, 0)" },
                { transform: "translate3d(0, " + -scrollDist + "px, 0)" }
              ],
              {
                duration: scrollDuration,
                easing: "linear",
                fill: "forwards"
              }
            );
            var rate = state.scrollSpeed / BASE_SPEED;
            if (typeof anim.updatePlaybackRate === "function") {
              anim.updatePlaybackRate(rate);
            } else {
              anim.playbackRate = rate;
            }
            anim.onfinish = function () {
              if (scrollAnim !== anim) return;
              commitAnimToScroll(false);
              stopAutoScroll();
            };
            scrollAnim = anim;
          } else {
            fallbackVirtualY = scrollStartY;
            fallbackLastTs = 0;
            fallbackRafId = requestAnimationFrame(fallbackStep);
          }
        }

        function scheduleResume(delayMs) {
          clearResumeTimer();
          if (!isScrolling || isTouching || drawer.open) return;
          resumeTimer = setTimeout(function () {
            resumeTimer = null;
            launchScrollAnimation();
          }, delayMs);
        }

        function withScrollResync(fn) {
          var wasActive = isScrolling && (scrollAnim !== null || fallbackRafId !== null);
          if (wasActive) {
            commitAnimToScroll(false);
            cancelFallbackScroll();
          }
          fn();
          if (wasActive) {
            launchScrollAnimation();
          }
        }

        function stopAutoScroll() {
          clearResumeTimer();
          cancelFallbackScroll();
          commitAnimToScroll(false);
          if (!isScrolling) return;
          isScrolling = false;
          updateScrollButton();
          releaseWakeLock();
        }

        function startAutoScroll() {
          if (isScrolling) return;
          if (window.scrollY >= getMaxScrollY() - 2) {
            window.scrollTo({ top: 0, behavior: "instant" });
          }
          isScrolling = true;
          updateScrollButton();
          acquireWakeLock();
          launchScrollAnimation();
        }

        function toggleAutoScroll() {
          if (isScrolling) stopAutoScroll();
          else startAutoScroll();
        }

        if (reciteNote) {
          reciteNote.addEventListener("toggle", function () {
            if (isScrolling && (scrollAnim !== null || fallbackRafId !== null)) {
              commitAnimToScroll(false);
              cancelFallbackScroll();
              launchScrollAnimation();
            }
          });
        }

        window.addEventListener(
          "wheel",
          function () {
            if (!isScrolling) return;
            if (scrollAnim) commitAnimToScroll(false);
            cancelFallbackScroll();
            scheduleResume(300);
          },
          { passive: true }
        );
        window.addEventListener(
          "touchstart",
          function () {
            isTouching = true;
            if (!isScrolling) return;
            if (scrollAnim) commitAnimToScroll(false);
            cancelFallbackScroll();
            clearResumeTimer();
          },
          { passive: true }
        );
        window.addEventListener(
          "touchend",
          function () {
            isTouching = false;
            if (isScrolling) scheduleResume(250);
          },
          { passive: true }
        );
        window.addEventListener(
          "touchcancel",
          function () {
            isTouching = false;
            if (isScrolling) scheduleResume(250);
          },
          { passive: true }
        );
        window.addEventListener(
          "scroll",
          function () {
            if (!isScrolling || ignoreScrollEvents) return;
            if (scrollAnim) {
              commitAnimToScroll(true);
              scheduleResume(300);
            } else if (fallbackRafId !== null) {
              fallbackVirtualY = window.scrollY;
            }
          },
          { passive: true }
        );
        window.addEventListener(
          "resize",
          function () {
            if (!isScrolling) return;
            if (scrollAnim) commitAnimToScroll(false);
            cancelFallbackScroll();
            scheduleResume(150);
          },
          { passive: true }
        );

        scrollToggleBtn.addEventListener("click", function () {
          toggleAutoScroll();
          scrollToggleBtn.blur();
        });
        scrollSlowerBtn.addEventListener("click", function () {
          setScrollSpeed(state.scrollSpeed - 4);
          scrollSlowerBtn.blur();
        });
        scrollFasterBtn.addEventListener("click", function () {
          setScrollSpeed(state.scrollSpeed + 4);
          scrollFasterBtn.blur();
        });

        // Navigation Drawer (Modern Web Guidance pattern + progressive fallbacks)
        if (!CSS.supports("animation-timeline: scroll()")) {
          scroller.addEventListener("scroll", function () {
            var w = sheet.offsetWidth || 1;
            var ratio = Math.max(0, Math.min(1, 1 - scroller.scrollLeft / w));
            drawer.style.setProperty("--drawer-backdrop", String(ratio));
          });
        }

        async function openDrawer() {
          closeSettings();
          if (isScrolling) {
            clearResumeTimer();
            cancelFallbackScroll();
            commitAnimToScroll(false);
          }
          drawer.showModal();
          if (!CSS.supports("scroll-initial-target", "nearest")) {
            scroller.scrollTo({ left: scroller.offsetWidth, behavior: "instant" });
            await new Promise(function (resolve) {
              requestAnimationFrame(function () {
                requestAnimationFrame(resolve);
              });
            });
          }
          scroller.scrollTo({ left: 0, behavior: "auto" });
        }

        function closeDrawer() {
          if (!drawer.open) return;
          scroller.scrollTo({ left: scroller.offsetWidth, behavior: "auto" });
        }

        function onDrawerOpened() {
          btnToc.setAttribute("aria-expanded", "true");
        }

        function onDrawerClosed() {
          if (drawer.open) drawer.close();
          btnToc.setAttribute("aria-expanded", "false");
          if (isScrolling) scheduleResume(300);
        }

        var visibleThreshold = 1 / Math.max(window.innerWidth, 320);
        var drawerObserver = new IntersectionObserver(
          function (entries) {
            var entry = entries[entries.length - 1];
            if (!entry) return;
            if (entry.intersectionRatio < visibleThreshold) {
              onDrawerClosed();
            } else if (entry.intersectionRatio >= 0.99) {
              onDrawerOpened();
            }
          },
          { root: drawer, threshold: [visibleThreshold, 0.99] }
        );
        drawerObserver.observe(sheet);

        btnToc.addEventListener("click", openDrawer);
        drawerCloseBtn.addEventListener("click", closeDrawer);
        drawer.addEventListener("click", function (event) {
          if (!sheet.contains(event.target)) {
            closeDrawer();
          }
        });
        drawer.addEventListener("cancel", function (event) {
          if (event.cancelable) {
            event.preventDefault();
            closeDrawer();
          }
        });

        tocLinks.forEach(function (link) {
          link.addEventListener("click", function (e) {
            e.preventDefault();
            var targetId = link.getAttribute("href").slice(1);
            var target = document.getElementById(targetId);
            closeDrawer();
            if (target) {
              var reduceMotion = window.matchMedia(
                "(prefers-reduced-motion: reduce)"
              ).matches;
              target.scrollIntoView({
                behavior: reduceMotion ? "auto" : "smooth",
                block: "start"
              });
            }
          });
        });

        // Active section highlight in TOC
        var sections = Array.from(document.querySelectorAll("[id^='sec-']"));
        if (sections.length > 0 && "IntersectionObserver" in window) {
          var setActiveSection = function (id) {
            tocLinks.forEach(function (a) {
              a.classList.toggle("active", a.getAttribute("href") === "#" + id);
            });
          };
          var secObserver = new IntersectionObserver(
            function (entries) {
              var visible = entries.filter(function (en) {
                return en.isIntersecting;
              });
              if (visible.length > 0) {
                visible.sort(function (a, b) {
                  return a.boundingClientRect.top - b.boundingClientRect.top;
                });
                setActiveSection(visible[0].target.id);
              }
            },
            { rootMargin: "-10% 0px -75% 0px", threshold: 0 }
          );
          sections.forEach(function (sec) {
            secObserver.observe(sec);
          });
          setActiveSection(sections[0].id);
        }

        // Keyboard shortcuts
        document.addEventListener("keydown", function (e) {
          if (e.key === "Escape" && !settingsPanel.hidden) {
            closeSettings();
            return;
          }
          if (drawer.open) return;
          var tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
          if (tag === "input" || tag === "textarea" || tag === "select") return;
          if (e.ctrlKey || e.metaKey || e.altKey) return;

          if (e.code === "Space") {
            e.preventDefault();
            toggleAutoScroll();
          } else if (e.key === "-" || e.key === "[") {
            e.preventDefault();
            setScrollSpeed(state.scrollSpeed - 4);
          } else if (e.key === "=" || e.key === "+" || e.key === "]") {
            e.preventDefault();
            setScrollSpeed(state.scrollSpeed + 4);
          } else if (e.key === "r" || e.key === "R") {
            withScrollResync(function () {
              state.hideRules = !state.hideRules;
              applyRulesVisibility();
              saveSettings();
            });
          } else if (e.key === "m" || e.key === "M") {
            withScrollResync(function () {
              var order = ["off", "en", "vi", "both"];
              var nextIdx = (order.indexOf(state.meaning) + 1) % order.length;
              state.meaning = order[nextIdx];
              applyMeaning();
              saveSettings();
            });
          }
        });

        loadState();
        applyScheme();
        applyRulesVisibility();
        applyMeaning();
        applyFontSize();
        applyTextAlign();
        applyScript();
        applyScrollSpeed();
        updateScrollButton();
      })();
    </script>
    <script src="./sw-register.js" defer></script>
  </body>
</html>
"""


def fetch_translation(lang: str, cache_dir: Path | None) -> dict[str, str]:
    """Fetch chapter 0 translation map from tipitakapali.org or read/write cache."""
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / f"vin04t_ch0_{lang}.json"
        if cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            return data["translations"][lang]

    url = f"{BASE_API}?lang={lang}&sentences=1"
    raw = None
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                raw = resp.read().decode("utf-8")
            break
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last_err = err
            if attempt < 3:
                time.sleep(2 * attempt)
    if raw is None:
        raise RuntimeError(f"Failed to fetch {url} after 3 attempts: {last_err}") from last_err
    data = json.loads(raw)

    if cache_dir is not None:
        (cache_dir / f"vin04t_ch0_{lang}.json").write_text(raw, encoding="utf-8")

    return data["translations"][lang]


def render_pali_inline(p_elem: ET.Element) -> tuple[str, str]:
    """Render inline Pāḷi HTML (preserving bold and paranum) and plain text."""
    html_parts: list[str] = []
    plain_parts: list[str] = []

    def push_text(txt: str | None) -> None:
        if not txt:
            return
        html_parts.append(html.escape(txt))
        plain_parts.append(txt)

    def normalize_whitespace_tokens(parts: list[str]) -> str:
        joined = "".join(parts)
        return re.sub(r"\s+", " ", joined).strip()

    push_text(p_elem.text)
    children = list(p_elem)
    i = 0
    while i < len(children):
        ch = children[i]
        if ch.tag == "pb":
            push_text(ch.tail)
            i += 1
            continue

        if ch.tag == "hi":
            rend = ch.attrib.get("rend")
            inner = "".join(ch.itertext())
            if rend == "bold":
                html_parts.append(f"<strong>{html.escape(inner)}</strong>")
                plain_parts.append(inner)
                push_text(ch.tail)
                i += 1
                continue

            if rend == "paranum":
                dot_text = ""
                tail = ch.tail
                if (
                    not (tail and tail.strip())
                    and i + 1 < len(children)
                    and children[i + 1].tag == "hi"
                    and children[i + 1].attrib.get("rend") == "dot"
                ):
                    dot_el = children[i + 1]
                    dot_text = "".join(dot_el.itertext())
                    tail = dot_el.tail
                    i += 1
                num_str = inner + dot_text
                html_parts.append(f'<span class="paranum">{html.escape(num_str)}</span>')
                plain_parts.append(num_str)
                push_text(tail)
                i += 1
                continue

            push_text(inner)
            push_text(ch.tail)
            i += 1
            continue

        inner_any = "".join(ch.itertext())
        push_text(inner_any)
        push_text(ch.tail)
        i += 1

    rendered_html = re.sub(r"\s+", " ", "".join(html_parts)).strip()
    # Ensure a space after <span class="paranum">...</span> if immediately followed by text without space
    rendered_html = re.sub(r'(<span class="paranum">[^<]+</span>)\s*', r"\1 ", rendered_html).strip()
    plain_text = normalize_whitespace_tokens(plain_parts)
    return rendered_html, plain_text


def leading_num(text: str) -> str | None:
    m = re.match(r"^(\d+)\.", text.strip())
    return m.group(1) if m else None


def build_html(xml_path: Path, out_path: Path, cache_dir: Path | None) -> None:
    tree = ET.parse(xml_path)
    ps = tree.getroot().findall(".//p")
    assert len(ps) == 522, f"Expected 522 <p> elements, found {len(ps)}"

    en_map = fetch_translation("en", cache_dir)
    vi_map = fetch_translation("vi", cache_dir)

    # Patch upstream corrupted EN sentence on paragraph 15
    en15 = en_map.get("15", "")
    if en15.startswith(CORRUPT_EN_15_PREFIX):
        en_map["15"] = FIXED_EN_15_PREFIX + en15[len(CORRUPT_EN_15_PREFIX):]
        en15_patched = True
    else:
        en15_patched = False

    entries_html: list[str] = []
    toc_items: list[str] = []
    rule_name_count = 0
    subhead_count = 0
    num_mismatches: list[tuple[int, str | None, str | None, str | None]] = []

    for idx, p in enumerate(ps):
        rend = p.attrib.get("rend", "")
        pali_html, plain_text = render_pali_inline(p)
        en_text = en_map.get(str(idx), "").strip()
        vi_text = vi_map.get(str(idx), "").strip()

        assert en_text, f"Missing EN translation at index {idx}"
        assert vi_text, f"Missing VI translation at index {idx}"

        xn, en_n, vn = leading_num(plain_text), leading_num(en_text), leading_num(vi_text)
        if xn != en_n or xn != vn:
            num_mismatches.append((idx, xn, en_n, vn))

        classes = ["entry"]
        entry_id_attr = ""
        tag = "p"

        if rend == "book":
            classes.append("entry-book")
            entry_id_attr = ' id="sec-0"'
            tag = "h1"
            toc_items.append(
                f'<li><a class="Drawer-link" href="#sec-0">'
                f'<span class="Drawer-link-pali">Pubbakaraṇa · Opening</span>'
                f'<span class="Drawer-link-sub">{html.escape(en_text)}</span>'
                f"</a></li>"
            )
        elif rend == "chapter":
            classes.append("entry-chapter")
        elif rend == "subhead":
            subhead_count += 1
            sec_id = f"sec-{subhead_count}"
            classes.append("entry-subhead")
            entry_id_attr = f' id="{sec_id}"'
            tag = "h2"
            toc_items.append(
                f'<li><a class="Drawer-link" href="#{sec_id}">'
                f'<span class="Drawer-link-pali">{html.escape(plain_text)}</span>'
                f'<span class="Drawer-link-sub">{html.escape(en_text)} · {html.escape(vi_text)}</span>'
                f"</a></li>"
            )
        elif rend == "centre":
            if "sikkhāpada" in plain_text.lower():
                classes.append("entry-centre")
                classes.append("is-rule-name")
                rule_name_count += 1
            else:
                classes.append("entry-centre")
                if idx == 0:
                    classes.append("entry-namo")
                elif plain_text.endswith(("niṭṭhitaṃ.", "niṭṭhitā.", "niṭṭhito.")):
                    classes.append("entry-closing")
        elif rend == "gatha1":
            classes.append("entry-gatha")
        elif rend == "gathalast":
            classes.extend(["entry-gatha", "entry-gatha-last"])
        else:
            classes.append("entry-body")

        entry_html = (
            f'<div class="{" ".join(classes)}" data-idx="{idx}"{entry_id_attr}>'
            f'<{tag} class="pali">{pali_html}</{tag}>'
            f'<div class="meaning">'
            f'<p class="meaning-en">{html.escape(en_text)}</p>'
            f'<p class="meaning-vi">{html.escape(vi_text)}</p>'
            f"</div>"
            f"</div>"
        )
        entries_html.append(entry_html)

    assert rule_name_count == 208, f"Expected 208 rule names, got {rule_name_count}"
    assert subhead_count == 9, f"Expected 9 subheads, got {subhead_count}"
    assert not num_mismatches, f"Found rule number mismatches: {num_mismatches}"

    output = HTML_TEMPLATE.replace("__TOC_ITEMS__", "\n            ".join(toc_items))
    output = output.replace("__ENTRIES__", "\n      ".join(entries_html))
    out_path.write_text(output, encoding="utf-8")

    print(
        f"Built {out_path} ({len(output):,} bytes): "
        f"{len(ps)} paragraphs, {rule_name_count} rule names, "
        f"{subhead_count} sections, EN[15] patched={en15_patched}, "
        f"0 number mismatches."
    )


def main() -> None:
    root_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Build patimokkha_ev_autoscroll.html")
    parser.add_argument("--xml", type=Path, default=root_dir / "pati_mokkha.xml")
    parser.add_argument("--out", type=Path, default=root_dir / "patimokkha_ev_autoscroll.html")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional directory to cache downloaded EN/VI JSON files",
    )
    args = parser.parse_args()
    build_html(args.xml, args.out, args.cache_dir)


if __name__ == "__main__":
    main()
