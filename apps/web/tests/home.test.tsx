import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Home } from "../src/app/home";

test("the landing page identifies the product and preview status", () => {
  const html = renderToStaticMarkup(<Home />);
  expect(html).toContain("ResearchRAG");
  expect(html).toContain("Development preview");
});
