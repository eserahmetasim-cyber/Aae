// Ekrandaki yazi katmanlari: .k[data-a][data-b] ogeleri zamaninda girer/cikar.
import { pencere, gecis } from './temel.js';

export function yaziKur() {
  for (const e of document.querySelectorAll('.alt')) e.innerHTML = `<span>${e.innerHTML}</span>`;
  const katman = [...document.querySelectorAll('.k[data-a]')];
  const kartlar = [...document.querySelectorAll('.kartlar .kart[data-a]')];
  return (t) => {
    for (const e of katman) {
      e.style.opacity = pencere(t, +e.dataset.a, +e.dataset.b, 0.35);
      e.style.transform = `translateY(${(1 - gecis(t, +e.dataset.a, +e.dataset.a + 0.35)) * 26}px)`;
    }
    for (const e of kartlar) e.style.opacity = gecis(t, +e.dataset.a, +e.dataset.a + 0.4);
  };
}
