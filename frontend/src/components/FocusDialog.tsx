import React, { useLayoutEffect, useRef } from "react";

const FOCUSABLE = "button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex='-1'])";

export function FocusDialog({ opener, labelledBy, onClose, children }: {
  opener: HTMLElement | null; labelledBy: string; onClose: () => void; children: React.ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const openerRef = useRef(opener);
  openerRef.current = opener;

  useLayoutEffect(() => {
    const node = dialog.current;
    if (!node) return;
    if (typeof node.showModal === "function") node.showModal();
    else node.setAttribute("open", ""); // jsdom has no native dialog implementation.
    node.focus();
    return () => {
      if (node.open) {
        if (typeof node.close === "function") node.close();
        else node.removeAttribute("open");
      }
      const target = openerRef.current;
      if (target?.isConnected && !target.closest("[hidden], [inert]") && !target.hasAttribute("disabled")
        && getComputedStyle(target).visibility !== "hidden" && getComputedStyle(target).display !== "none") target.focus();
    };
  }, []);

  return <dialog ref={dialog} className="why" aria-modal="true" aria-labelledby={labelledBy} tabIndex={-1}
    onCancel={event => { event.preventDefault(); onClose(); }}
    onClick={event => {
      if (event.target !== event.currentTarget) return;
      const { left, right, top, bottom } = event.currentTarget.getBoundingClientRect();
      if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) onClose();
    }}
    onKeyDown={event => {
      if (event.key === "Escape") { event.preventDefault(); onClose(); return; }
      if (event.key !== "Tab") return;
      const controls = Array.from(event.currentTarget.querySelectorAll<HTMLElement>(FOCUSABLE))
        .filter(element => !element.closest("[hidden], [inert]") && getComputedStyle(element).visibility !== "hidden");
      if (!controls.length) { event.preventDefault(); return; }
      const first = controls[0], last = controls[controls.length - 1];
      if (event.shiftKey && (event.target === first || event.target === event.currentTarget)) {
        event.preventDefault(); last.focus();
      } else if (!event.shiftKey && event.target === last) {
        event.preventDefault(); first.focus();
      }
    }}>
    {children}
  </dialog>;
}
