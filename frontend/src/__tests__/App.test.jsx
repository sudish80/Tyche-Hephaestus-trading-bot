import React from "react";
import { render, screen } from "@testing-library/react";
import App from "../App";

test("renders dashboard title", () => {
  render(<App />);
  expect(screen.getByText(/Trading System Dashboard/i)).toBeInTheDocument();
});
