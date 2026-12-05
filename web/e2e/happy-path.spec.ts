import path from "node:path";
import { expect, test } from "@playwright/test";

const SCREENSHOT_DIR =
  process.env.SCREENSHOT_DIR ||
  path.join(process.cwd(), "test-results", "screenshots");

test("full happy path and flat UI computed border-radius check", async ({
  page,
}) => {
  const email = `e2e_${Date.now()}@example.com`;

  // 1. Styleguide computed border-radius check (0px on button, input, panel)
  await page.goto("/styleguide");
  const btn = page.locator("button").first();
  const inp = page.locator("input").first();
  const panel = page.locator("section").first();
  await expect(btn).toBeVisible();
  expect(
    await btn.evaluate((el) => getComputedStyle(el).borderRadius)
  ).toBe("0px");
  expect(
    await inp.evaluate((el) => getComputedStyle(el).borderRadius)
  ).toBe("0px");
  expect(
    await panel.evaluate((el) => getComputedStyle(el).borderRadius)
  ).toBe("0px");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/01-styleguide.png`, fullPage: true });

  // 2. Landing -> Signup
  await page.goto("/");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/02-landing.png`, fullPage: true });
  await page.getByRole("link", { name: "Start free" }).click();
  await expect(page).toHaveURL(/\/signup/);
  await page.getByLabel("EMAIL").fill(email);
  await page.getByLabel("PASSWORD", { exact: true }).fill("strongpass123");
  await page.getByLabel("CONFIRM PASSWORD", { exact: true }).fill("strongpass123");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/onboarding/, { timeout: 15000 });

  // 3. Onboarding 4 steps
  await page.getByLabel("BRANCH OR MAJOR").fill("Computer Science");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/03-onboarding.png`, fullPage: true });
  await page.getByRole("button", { name: "Save and continue" }).click();

  await expect(page.getByRole("heading", { name: "2 SKILLS" })).toBeVisible();
  await page.getByRole("button", { name: "2", exact: true }).first().click();
  await page.getByRole("button", { name: "Save skills" }).click();

  await expect(page.getByRole("heading", { name: "3 INTERESTS" })).toBeVisible();
  await page.locator('input[type="checkbox"]').first().check({ force: true });
  await page.getByRole("button", { name: "Save interests" }).click();

  await expect(page.getByRole("heading", { name: "4 GOAL" })).toBeVisible();
  await page.getByRole("button", { name: "Save and view careers" }).click();
  await expect(page).toHaveURL(/\/careers/, { timeout: 15000 });

  // 4. Careers -> Choose path
  await expect(page.getByText("Career matches")).toBeVisible({
    timeout: 15000,
  });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/04-careers.png`, fullPage: true });
  await page.getByRole("button", { name: "Choose path" }).first().click();
  await expect(page).toHaveURL(/\/quiz/, { timeout: 15000 });

  // 5. Quiz -> Start and complete 5 questions
  await expect(page.getByText("Skill quiz")).toBeVisible({ timeout: 15000 });
  await page.getByRole("button", { name: "Start quiz" }).click();
  for (let i = 0; i < 5; i++) {
    await expect(page.getByText(`Q ${i + 1} / 5`)).toBeVisible({ timeout: 15000 });
    await page.keyboard.press("a");
    if (i === 0) {
      await page.screenshot({ path: `${SCREENSHOT_DIR}/05-quiz.png`, fullPage: true });
    }
    if (i < 4) {
      await page.getByRole("button", { name: "Next question" }).click();
    } else {
      await page.getByRole("button", { name: "Finish quiz" }).click();
    }
  }
  await expect(page.getByRole("heading", { name: "QUIZ RESULTS" })).toBeVisible({ timeout: 15000 });
  await page.getByRole("link", { name: "Inspect gap analysis" }).click();
  await expect(page).toHaveURL(/\/gap/, { timeout: 15000 });

  // 6. Gap -> Build roadmap (SSE stream)
  await expect(page.getByRole("heading", { name: "Gap analysis" })).toBeVisible({ timeout: 15000 });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/06-gap.png`, fullPage: true });
  await page.getByRole("button", { name: "Build roadmap" }).click();
  await expect(page).toHaveURL(/\/roadmap/, { timeout: 15000 });
  await expect(page.getByRole("heading", { name: "Study roadmap" })).toBeVisible({ timeout: 25000 });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/07-roadmap.png`, fullPage: true });

  // 7. Check initial dashboard score, complete a task, verify score changes
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "READINESS", exact: true })).toBeVisible({ timeout: 15000 });
  const beforeScore = await page
    .locator("section")
    .filter({ hasText: /^READINESS/ })
    .first()
    .innerText();

  await page.goto("/roadmap");
  const firstCheckbox = page.locator('input[type="checkbox"]').first();
  await firstCheckbox.check({ force: true });
  await page.waitForTimeout(500);

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "READINESS", exact: true })).toBeVisible({ timeout: 15000 });
  const afterScore = await page
    .locator("section")
    .filter({ hasText: /^READINESS/ })
    .first()
    .innerText();
  expect(afterScore).not.toBe(beforeScore);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/08-dashboard.png`, fullPage: true });

  // 8. Visit secondary pages for visual proof
  await page.goto("/projects");
  await expect(page.getByRole("heading", { name: "Portfolio projects" })).toBeVisible({ timeout: 15000 });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/09-projects.png`, fullPage: true });

  await page.goto("/interview");
  await expect(page.getByRole("heading", { name: "Mock interview" })).toBeVisible({ timeout: 15000 });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/10-interview.png`, fullPage: true });

  await page.goto("/insights");
  await expect(page.getByRole("heading", { name: "CONVERSION FUNNEL" })).toBeVisible({ timeout: 15000 });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/11-insights.png`, fullPage: true });
});
