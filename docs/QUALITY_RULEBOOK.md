# Quality Rulebook

Quality is a statement about data suitability, not a flight-safety decision. The machine-readable rules are in `config/quality-rules.yaml`.

| State | Meaning | latest_state/map treatment |
|---|---|---|
| `VALID` | Required identity, time, and position values are structurally valid. | Eligible for latest state and display. |
| `WARNING` | A value is usable with an explicit limitation: stale data, unknown altitude reference, or duplicate/out-of-order trace. | Preserve and label; do not use an unsuitable record for 4D evidence. |
| `INVALID` | A required value or range is invalid. | Preserve raw/canonical diagnostic; exclude from latest state and map. |
| `QUARANTINED` | Identity/profile/contract mapping is unsafe or unsupported. | Preserve isolated diagnostic; no common-state publication. |

`observed_at_utc` is the source observation time and `received_at_utc` is the MCL receipt time. They must never be conflated. Missing source values remain `null`; battery, state, mission, and altitude reference must not be synthesized. A valid altitude is the paired `value_m` and `reference` object.
