# Dinesh AI Academy: brand and licensing

**Website:** <https://dineshaiacademy.com> · **Privacy policy:** <https://dineshaiacademy.com/privacy-policy.html> · **Support:** support@dineshaiacademy.com · **Tagline:** *Skills Today. Lead Tomorrow.*

## Licensing in plain words

- The **Report & Dashboard Studio** Claude plugin and `.mcpb` extension are under the **[MIT License](plugins/server/LICENSE)**.
  Anyone may use, copy, modify, distribute and sell it, for personal **and** commercial purposes, for free.
  The only condition is to keep the copyright and license notice.
- The **brand** is not part of that grant. The name **Dinesh AI Academy**, the **"DA" logo** (`plugins/server/.claude-plugin/icon.png`), the founder's photo,
  the wordmark and the tagline are trademarks of Dinesh AI Academy.
- **Database drivers** downloaded on first use keep their own licenses. SAP's `hdbcli` driver is SAP's software
  under the *SAP Developer License Agreement*, not MIT: read SAP's terms before using it in production.
  See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

This is a practical summary, not legal advice. Have a lawyer review it before you rely on it in a contract or a
store listing.

## Using the brand

| You may | You may not |
|---|---|
| Say the extension is "built by Dinesh AI Academy" and link to the website | Suggest Dinesh AI Academy endorses, sponsors or supports your product or modified version |
| Keep the logo and name in an **unmodified** copy of the extension | Use the name or logo for a different product, a modified fork or your own business |
| Fork and rename your own version under the MIT License | Alter or recolor the logo, or imitate the brand so it could be mistaken for ours |

If you publish a modified version, **change the extension's `name`, `display_name`, icon and author** in
`setup/build_mcpb.py`, and keep the MIT notice.

## Logo

`plugins/server/.claude-plugin/icon.png` is the official logo: the **"DA" monogram with the "Dinesh" script wordmark** in a glowing electric-blue
ring on a near-black disc (512 × 512 PNG, transparent corners). It is the extension's icon in Claude Desktop. The same mark
as a simplified favicon is a dark rounded square with a navy disc, a blue ring and a white **D** with a blue **A**.

## Colors

**Logo and favicon (the identity):**

| Role | Name | Hex |
|---|---|---|
| Accent, electric blue | Brand blue | `#00A8FF` |
| Accent, deep blue | Brand blue deep | `#006EFF` |
| Background, near black | Space | `#050816` |
| Background, navy | Navy | `#0B1F3A` |
| Text on dark | White | `#FFFFFF` |

**Website interface (supporting palette):**

| Role | Name | Hex |
|---|---|---|
| Primary | Navy | `#10233F` |
| Primary, deep | Navy deep | `#0A1730` |
| Primary, soft | Navy soft | `#1B3358` |
| Highlight | Amber | `#F59E0B` |
| Highlight, dark | Amber dark | `#B45309` |
| Text | Ink | `#1B2A41` |
| Text, secondary | Muted | `#5B6B84` |
| Background | Mist | `#F3F6FB` |
| Lines | Line | `#E1E8F3` |

## Fonts

| Use | Font | Fallback |
|---|---|---|
| Logo / favicon letters | **Space Grotesk** (bold) | Arial, sans-serif |
| Website headings | **Poppins** | Inter, sans-serif |
| Body | **Inter** | system UI, Segoe UI, Roboto, Arial |
| Code | **JetBrains Mono** | Consolas, monospace |

## Founder photo

A portrait of the founder is part of the Academy's personal branding, but it is **not** included in this repository or
in the extension: a personal photo should not be under the MIT License, and the extension doesn't need it. Use it only on
your own website and materials.
