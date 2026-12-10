// The water piled against the hull (the browser's water/bowwave.js): its
// surface normal, with small ripples racing aft over it so the lifted water
// glints and moves like a sheet of fast water rather than a still surface.
// Also where it reflects the sky. Unreal's world: z is up.
struct FBowNoise
{
	float Hash(float2 p)
	{
		float3 p3 = frac(float3(p.xyx) * 0.1031);
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.x + p3.y) * p3.z);
	}
	float Value(float2 p)
	{
		float2 i = floor(p), f = frac(p);
		float2 u = f * f * (3 - 2 * f);
		return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), u.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), u.x), u.y);
	}
};
FBowNoise nz;
float3 n = normalize(N) * Sign;
float2 rq = float2((Flow.x - FlowPast) * 2.6, Flow.y * 3.2) / sqrt(Scale);
float e = 0.35;
float r0 = nz.Value(rq + float2(0, Time * 0.6));
float gx = nz.Value(rq + float2(e, Time * 0.6)) - r0;
float gy = nz.Value(rq + float2(0, e + Time * 0.6)) - r0;
float3 t1 = normalize(cross(n, float3(0, 0, 1)) + 1e-4);
float3 t2 = normalize(cross(t1, n));
n = normalize(n + (t1 * gx + t2 * gy) * 0.9);
if (dot(n, V) < 0) n = normalize(n + V * (0.05 - dot(n, V)));
float3 R = reflect(-V, n);
Reflection = normalize(float3(R.x, R.y, max(R.z, 0) + 0.01));
return n;
