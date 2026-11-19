"""Single-field customer autocomplete built with Streamlit Components v2."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import streamlit as st


_CUSTOMER_AUTOCOMPLETE = st.components.v2.component(
    "customer_autocomplete",
    html="""
    <div class="customer-autocomplete">
      <label for="customer-query">Customer</label>
      <div class="input-wrap">
        <input
          id="customer-query"
          type="search"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded="false"
          aria-controls="customer-results"
          autocomplete="off"
        />
        <span class="chevron" aria-hidden="true">⌄</span>
      </div>
      <div id="customer-results" class="results" role="listbox" hidden></div>
    </div>
    """,
    css="""
    .customer-autocomplete {
      color: var(--st-text-color);
      font-family: var(--st-font);
      font-size: var(--st-base-font-size);
      width: 100%;
    }
    label {
      display: block;
      margin-bottom: 0.35rem;
    }
    .input-wrap {
      position: relative;
    }
    input {
      box-sizing: border-box;
      width: 100%;
      min-height: 2.5rem;
      padding: 0.55rem 2.2rem 0.55rem 0.75rem;
      color: var(--st-text-color);
      background: var(--st-secondary-background-color);
      border: 1px solid var(--st-widget-border-color, var(--st-border-color));
      border-radius: var(--st-base-radius);
      font: inherit;
      outline: none;
    }
    input:focus {
      border-color: var(--st-primary-color);
      box-shadow: 0 0 0 1px var(--st-primary-color);
    }
    .chevron {
      position: absolute;
      right: 0.8rem;
      top: 50%;
      transform: translateY(-55%);
      color: var(--st-text-color);
      pointer-events: none;
    }
    .results {
      margin-top: 0.25rem;
      max-height: 18rem;
      overflow-y: auto;
      background: var(--st-background-color);
      border: 1px solid var(--st-widget-border-color, var(--st-border-color));
      border-radius: var(--st-base-radius);
      box-shadow: 0 0.25rem 0.75rem rgba(0, 0, 0, 0.14);
    }
    .option {
      box-sizing: border-box;
      width: 100%;
      padding: 0.65rem 0.75rem;
      color: var(--st-text-color);
      background: transparent;
      border: 0;
      border-bottom: 1px solid var(--st-border-color-light, var(--st-border-color));
      font: inherit;
      text-align: left;
      cursor: pointer;
    }
    .option:last-child {
      border-bottom: 0;
    }
    .option:hover,
    .option:focus {
      background: var(--st-secondary-background-color);
      outline: none;
    }
    .option-primary {
      display: block;
      font-size: 1rem;
      font-weight: 500;
      line-height: 1.35;
    }
    .option-secondary {
      display: block;
      margin-top: 0.15rem;
      color: var(--st-text-color);
      font-size: 0.88rem;
      line-height: 1.3;
      opacity: 0.68;
    }
    .empty {
      padding: 0.65rem 0.75rem;
      color: var(--st-text-color);
      opacity: 0.7;
    }
    """,
    js="""
    export default function (component) {
      const { data, parentElement, setStateValue } = component
      const input = parentElement.querySelector("#customer-query")
      const results = parentElement.querySelector("#customer-results")
      if (!input || !results) return

      const options = Array.isArray(data?.options) ? data.options : []
      const selectedLabel = data?.selected_label ?? ""
      input.placeholder = data?.placeholder ?? "Type to search"
      if (!input.value && selectedLabel) input.value = selectedLabel

      const closeResults = () => {
        results.hidden = true
        results.replaceChildren()
        input.setAttribute("aria-expanded", "false")
      }

      const renderResults = () => {
        const query = input.value.trim().toLocaleLowerCase()
        results.replaceChildren()
        if (!query) {
          closeResults()
          return
        }

        const terms = query.split(/\s+/).filter(Boolean)
        const matches = options
          .filter(option => {
            const searchText = String(option.search_text ?? "").toLocaleLowerCase()
            return terms.every(term => searchText.includes(term))
          })
          .slice(0, 10)

        if (!matches.length) {
          const empty = document.createElement("div")
          empty.className = "empty"
          empty.textContent = "No matching active customer"
          results.appendChild(empty)
        } else {
          for (const option of matches) {
            const button = document.createElement("button")
            button.type = "button"
            button.className = "option"
            button.setAttribute("role", "option")
            button.setAttribute(
              "aria-label",
              `${option.display_name} · ${option.entity} · ${option.owner}`
            )
            const primary = document.createElement("span")
            primary.className = "option-primary"
            primary.textContent = option.display_name
            const secondary = document.createElement("span")
            secondary.className = "option-secondary"
            secondary.textContent = `${option.entity} · ${option.owner}`
            button.append(primary, secondary)
            button.onclick = () => {
              input.value = option.display_name
              closeResults()
              setStateValue("selected_id", String(option.id))
            }
            results.appendChild(button)
          }
        }
        results.hidden = false
        input.setAttribute("aria-expanded", "true")
      }

      input.oninput = renderResults
      input.onfocus = () => {
        if (input.value.trim() && input.value !== selectedLabel) renderResults()
      }
      input.onkeydown = event => {
        if (event.key === "Escape") closeResults()
      }
    }
    """,
)


def customer_autocomplete(
    options: Sequence[Mapping[str, Any]],
    *,
    selected_id: str | None = None,
    key: str,
) -> str | None:
    """Render a customer input that stays empty until the user types."""
    selected_id = str(selected_id or "")
    selected_label = next(
        (
            str(option.get("display_name") or "")
            for option in options
            if str(option.get("id") or "") == selected_id
        ),
        "",
    )
    result = _CUSTOMER_AUTOCOMPLETE(
        key=key,
        data={
            "options": list(options),
            "selected_label": selected_label,
            "placeholder": (
                "Type Entity, Customer Owner, or Display Name to search"
            ),
        },
        default={"selected_id": selected_id},
        on_selected_id_change=lambda: None,
    )
    value = getattr(result, "selected_id", "")
    return str(value) if value else None
