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
    fireEvent.click(screen.getByRole("button", { name: /سودآورها/ }));
    fireEvent.click(screen.getByRole("button", { name: "غربال صعودی" }));
    expect(screen.getByText("کنترل تحلیل BTC")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /سبد خرید/ }));
    expect(screen.getByText("محتوای سبد")).toBeVisible();
  });
});
