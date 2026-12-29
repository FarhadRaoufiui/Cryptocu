import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("../features/analysis/controls/AnalysisControls", () => ({
  default: ({ externalCoin }: { externalCoin?: string }) => <div>کنترل تحلیل {externalCoin}</div>,
}));
vi.mock("../features/analysis/results/AnalysisResults", () => ({ default: () => <div>نتایج تحلیل</div> }));
vi.mock("../features/screens/Screen", () => ({
  Screen: ({ down, onAnalyze }: { down: boolean; onAnalyze: (coin: string) => void }) =>
    <button onClick={() => onAnalyze("BTC")}>{down ? "غربال نزولی" : "غربال صعودی"}</button>,
}));
vi.mock("../features/portfolio/Portfolio", () => ({ Portfolio: () => <div>محتوای سبد</div> }));
vi.mock("../features/macro/Macro", () => ({ default: () => <div>محتوای دلار و طلا</div> }));

describe("navigation", () => {
  it("opens sections lazily and returns a selected screen coin to analysis", () => {
    render(<App />);
    expect(screen.getByText("کنترل تحلیل")).toBeVisible();
    expect(screen.queryByText("غربال صعودی")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: /سودآورها/ }));
    fireEvent.click(screen.getByRole("button", { name: "غربال صعودی" }));
    expect(screen.getByText("کنترل تحلیل BTC")).toBeVisible();
    fireEvent.click(screen.getByRole("tab", { name: /سبد خرید/ }));
    expect(screen.getByText("محتوای سبد")).toBeVisible();
  });

  it("exposes labelled panels and permits keyboard navigation without starting a screen request", () => {
    render(<App />);
    const analysis = screen.getByRole("tab", { name: "تحلیل ارز" });
    const upside = screen.getByRole("tab", { name: "سودآورها" });
    expect(analysis).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: "تحلیل ارز" })).toBeVisible();
    analysis.focus();
    fireEvent.keyDown(analysis, { key: "ArrowLeft" });
    expect(upside).toHaveFocus();
    expect(analysis).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByText("غربال صعودی")).not.toBeInTheDocument();
    fireEvent.click(upside);
    expect(upside).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: "سودآورها" })).toBeVisible();
  });
});
