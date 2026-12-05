import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { GOAL_ROLE_OPTIONS, SKILL_CATALOG, skillName } from "@/lib/catalog";

interface RoleJsonEntry {
  id: string;
  name: string;
  skills: { skill_id: string; name: string }[];
}

function loadRolesJson(): RoleJsonEntry[] {
  const rolesPath = path.resolve(
    import.meta.dirname,
    "../../../api/data/roles.json"
  );
  return JSON.parse(readFileSync(rolesPath, "utf8")) as RoleJsonEntry[];
}

describe("catalog", () => {
  it("has 30 unique skills matching roles.json IDs", () => {
    const roles = loadRolesJson();
    const roleSkillIds = new Set<string>();
    for (const role of roles) {
      for (const skill of role.skills) {
        roleSkillIds.add(skill.skill_id);
      }
    }

    expect(SKILL_CATALOG).toHaveLength(30);
    const catalogIds = SKILL_CATALOG.map((s) => s.skill_id);
    expect(new Set(catalogIds).size).toBe(30);
    expect(new Set(catalogIds)).toEqual(roleSkillIds);

    expect(catalogIds).toContain("pandas-numpy");
    expect(catalogIds).toContain("ml-fundamentals");
    expect(catalogIds).toContain("rest-apis");
  });

  it("has 8 goal role options matching roles.json", () => {
    const roles = loadRolesJson();
    expect(GOAL_ROLE_OPTIONS).toHaveLength(8);
    expect(GOAL_ROLE_OPTIONS.map((r) => r.id)).toEqual(roles.map((r) => r.id));
    expect(GOAL_ROLE_OPTIONS.map((r) => r.id)).toContain("ai-ml-engineer");
  });

  it("resolves known skill IDs and falls back to raw ID for unknown IDs", () => {
    expect(skillName("pandas-numpy")).toBe("Pandas & NumPy");
    expect(skillName("ml-fundamentals")).toBe("Machine Learning Fundamentals");
    expect(skillName("rest-apis")).toBe("REST APIs & Auth");
    expect(skillName("unknown-custom-skill")).toBe("unknown-custom-skill");
  });
});
