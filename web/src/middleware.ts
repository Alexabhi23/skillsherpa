import { NextRequest, NextResponse } from "next/server";

const PROTECTED_PREFIXES = [
  "/onboarding",
  "/careers",
  "/quiz",
  "/gap",
  "/roadmap",
  "/dashboard",
  "/projects",
  "/interview",
  "/insights",
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (!isProtected) {
    return NextResponse.next();
  }

  const token =
    request.cookies.get("session_token")?.value ||
    request.cookies.get("__Secure-neon-auth.session_token")?.value ||
    request.cookies.get("neon-auth.session_token")?.value;
  if (!token) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/onboarding/:path*",
    "/careers/:path*",
    "/quiz/:path*",
    "/gap/:path*",
    "/roadmap/:path*",
    "/dashboard/:path*",
    "/projects/:path*",
    "/interview/:path*",
    "/insights/:path*",
  ],
};
