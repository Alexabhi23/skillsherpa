import { getNeonAuth } from "@/lib/neon-auth";

type RouteCtx = { params: Promise<{ path: string[] }> };

export async function GET(req: Request, ctx: RouteCtx) {
  return getNeonAuth().handler().GET(req, ctx);
}

export async function POST(req: Request, ctx: RouteCtx) {
  return getNeonAuth().handler().POST(req, ctx);
}

export async function PUT(req: Request, ctx: RouteCtx) {
  return getNeonAuth().handler().PUT(req, ctx);
}

export async function DELETE(req: Request, ctx: RouteCtx) {
  return getNeonAuth().handler().DELETE(req, ctx);
}

export async function PATCH(req: Request, ctx: RouteCtx) {
  return getNeonAuth().handler().PATCH(req, ctx);
}
