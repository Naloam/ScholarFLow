import { expect, test } from "@playwright/test";

test("requires sign-in before accessing projects @auth-required", async ({ page, request }) => {
  const port = process.env.SCHOLARFLOW_E2E_BACKEND_PORT ?? "8000";
  const projects = `http://127.0.0.1:${port}/api/research-harness/projects`;
  expect((await request.get(projects)).status()).toBe(401);

  await page.goto("/settings");
  await page.getByPlaceholder("email", { exact: true }).fill("ci-user@example.test");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("ci-user@example.test", { exact: true })).toBeVisible();

  const authenticated = page.waitForResponse((response) => response.url() === projects);
  await page.goto("/");
  expect((await authenticated).status()).toBe(200);
  await expect(page.getByRole("link", { name: /e2e_negative_fixture/ })).toBeVisible();
});
