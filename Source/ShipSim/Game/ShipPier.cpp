#include "ShipPier.h"

#include "ShipData.h"
#include "ShipSession.h"
#include "WaveSea.h"

#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace
{
	/** Triangles being gathered, in sim metres from an origin. */
	struct FBuild
	{
		TArray<FVector> Verts, Normals;
		TArray<int32> Index;
		TArray<FLinearColor> Colours;

		int32 Vertex(const ss::Vec3& P, const ss::Vec3& N, const FLinearColor& Colour)
		{
			Verts.Add(ShipData::ToUE(P));
			Normals.Add(ShipData::DirToUE(N));
			Colours.Add(Colour);
			return Verts.Num() - 1;
		}
		/** A triangle, turned so that its front faces along its normals. */
		void Triangle(int32 A, int32 B, int32 C)
		{
			// Unreal's front-face convention, as in ShipWorld.
			const FVector Face = FVector::CrossProduct(Verts[B] - Verts[C], Verts[A] - Verts[C]);
			if (FVector::DotProduct(Face, Normals[A] + Normals[B] + Normals[C]) < 0) Swap(B, C);
			Index.Append({A, B, C});
		}
		void Quad(const ss::Vec3& A, const ss::Vec3& B, const ss::Vec3& C, const ss::Vec3& D, const ss::Vec3& N, const FLinearColor& Colour)
		{
			const int32 I = Vertex(A, N, Colour), J = Vertex(B, N, Colour), K = Vertex(C, N, Colour), L = Vertex(D, N, Colour);
			Triangle(I, J, K);
			Triangle(I, K, L);
		}
		/** A box centred at C with half-sizes along the axes X, Y (up) and Z. */
		void Box(const ss::Vec3& C, const ss::Vec3& X, double HX, double HY, const ss::Vec3& Z, double HZ, const FLinearColor& Colour)
		{
			const ss::Vec3 Y(0, 1, 0);
			const ss::Vec3 Axes[3] = {X, Y, Z};
			const double Half[3] = {HX, HY, HZ};
			for (int32 Axis = 0; Axis < 3; Axis++)
				for (const double Side : {-1.0, 1.0})
				{
					const ss::Vec3 N = Axes[Axis] * Side;
					const ss::Vec3 U = Axes[(Axis + 1) % 3] * Half[(Axis + 1) % 3];
					const ss::Vec3 W = Axes[(Axis + 2) % 3] * Half[(Axis + 2) % 3];
					const ss::Vec3 M = C + N * Half[Axis];
					Quad(M - U - W, M + U - W, M + U + W, M - U + W, N, Colour);
				}
		}
		/** A tube from P to Q, with radius R0 at P and R1 at Q; Cap closes the Q end. */
		void Tube(const ss::Vec3& P, const ss::Vec3& Q, double R0, double R1, int32 Sides, bool bCap, const FLinearColor& Colour)
		{
			const ss::Vec3 Along = (Q - P).Normalized();
			const ss::Vec3 Side = Along.Cross(std::fabs(Along.y) < 0.9 ? ss::Vec3(0, 1, 0) : ss::Vec3(1, 0, 0)).Normalized();
			const ss::Vec3 Other = Along.Cross(Side);
			const int32 First = Verts.Num();
			for (int32 I = 0; I <= Sides; I++)
			{
				const double A = 2 * ss::kPi * I / Sides;
				const ss::Vec3 N = Side * std::cos(A) + Other * std::sin(A);
				Vertex(P + N * R0, N, Colour);
				Vertex(Q + N * R1, N, Colour);
			}
			for (int32 I = 0; I < Sides; I++)
			{
				const int32 A = First + 2 * I;
				Triangle(A, A + 2, A + 3);
				Triangle(A, A + 3, A + 1);
			}
			if (!bCap) return;
			const int32 Middle = Vertex(Q, Along, Colour);
			for (int32 I = 0; I <= Sides; I++)
			{
				const double A = 2 * ss::kPi * I / Sides;
				Vertex(Q + (Side * std::cos(A) + Other * std::sin(A)) * R1, Along, Colour);
			}
			for (int32 I = 0; I < Sides; I++) Triangle(Middle, Middle + 1 + I, Middle + 2 + I);
		}
	};

	FLinearColor Hex(uint32 Rgb)
	{
		return FLinearColor::FromSRGBColor(FColor((Rgb >> 16) & 255, (Rgb >> 8) & 255, Rgb & 255));
	}

	constexpr int32 kSegments = 24;  // along a rope
}

AShipPier::AShipPier()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Deck = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Deck"));
	Rope = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Rope"));
	for (UProceduralMeshComponent* Part : {Deck.Get(), Rope.Get()})
	{
		Part->SetupAttachment(RootComponent);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

// Round the pier's own middle: x east, y up, z south, as the sim has it.
void AShipPier::BuildPier(const FShipSession& Session)
{
	Deck->ClearAllMeshSections();
	const ss::Pier* P = Session.Job.Pier;
	if (!P) return;
	const ss::Vec3 Along(P->alongX, 0, P->alongZ), Out(P->outX, 0, P->outZ), Up(0, 1, 0);
	/** a along the face, y up, o out over the water, from the head's middle. */
	const auto At = [&](double A, double Y, double O) { return Along * A + Out * O + Up * Y; };
	const auto Local = [&](double X, double Z, double& A, double& O) {
		const double DX = X - P->centreX, DZ = Z - P->centreZ;
		A = DX * P->alongX + DZ * P->alongZ;
		O = DX * P->outX + DZ * P->outZ;
	};

	FBuild B;
	for (const ss::DeckBox& Slab : P->boxes)
	{
		double A = 0, O = 0;
		Local(Slab.x, Slab.z, A, O);
		B.Box(At(A, P->deck - 0.4, O), Along, Slab.lenAlong / 2, 0.4, Out, Slab.lenOut / 2, Hex(0xb9b6ad));
		// Piles about every 6 m under the deck.
		const int32 NA = FMath::Max(1, FMath::RoundToInt((Slab.lenAlong - 2) / 6));
		const int32 NO = FMath::Max(1, FMath::RoundToInt((Slab.lenOut - 2) / 6));
		for (int32 I = 0; I <= NA; I++)
			for (int32 K = 0; K <= NO; K++)
			{
				const double PA = A + (static_cast<double>(I) / NA - 0.5) * (Slab.lenAlong - 2);
				const double PO = O + (static_cast<double>(K) / NO - 0.5) * (Slab.lenOut - 2);
				B.Tube(At(PA, P->deck - 12.8, PO), At(PA, P->deck - 0.8, PO), 0.35, 0.35, 8, false, Hex(0x6f6b62));
			}
	}
	// Fenders: black rubber hung along the face, 4 m apart.
	double FA = 0, FB = 0, Face = 0, Unused = 0;
	Local(P->runAX, P->runAZ, FA, Face);
	Local(P->runBX, P->runBZ, FB, Unused);
	for (double A = FMath::Min(FA, FB); A <= FMath::Max(FA, FB) + 1e-6; A += 4)
		B.Tube(At(A, P->deck - 2.4, Face + 0.45), At(A, P->deck - 0.2, Face + 0.45), 0.45, 0.45, 10, true, Hex(0x151515));
	// A timber rubbing strip along the deck edge.
	B.Box(At((FA + FB) / 2, P->deck - 0.25, Face + 0.12), Along, FMath::Abs(FB - FA) / 2, 0.15, Out, 0.125, Hex(0x5b4632));
	for (const ss::Bollard& Post : P->bollards)
	{
		double A = 0, O = 0;
		Local(Post.x, Post.z, A, O);
		B.Tube(At(A, P->deck, O), At(A, P->deck + 0.55, O), 0.28, 0.22, 10, false, Hex(0x2a2a2a));
		B.Tube(At(A, P->deck + 0.54, O), At(A, P->deck + 0.62, O), 0.32, 0.32, 10, true, Hex(0x2a2a2a));
	}
	// Berth marks: white bars at each end of the berth, a yellow one mid-way.
	if (P->hasBerth)
	{
		double Mid = 0, O = 0;
		Local(P->berthX, P->berthZ, Mid, O);
		for (const double S : {-P->berthLength / 2, 0.0, P->berthLength / 2})
			B.Box(At(Mid + S, P->deck + 0.03, Face - 0.9), Along, 0.2, 0.025, Out, 0.8, Hex(S == 0 ? 0xf2c21a : 0xf4f4f0));
	}
	Deck->SetWorldLocation(ShipData::ToUE(P->centreX, 0, P->centreZ));
	Deck->CreateMeshSection_LinearColor(0, B.Verts, B.Index, B.Normals, TArray<FVector2D>(), B.Colours, TArray<FProcMeshTangent>(), false, false);
	// The concrete in the grain of the scans (setup.py "roads"), if they are here (README, Roads).
	UMaterialInterface* Concrete = LoadObject<UTexture>(nullptr, TEXT("/Game/Textures/Ground/T_Concrete_C.T_Concrete_C"))
		? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Built.M_Built")) : nullptr;
	if (Concrete || Material) Deck->SetMaterial(0, Concrete ? Concrete : Material.Get());
}

// The browser's special mark: a yellow can on a dark skirt, a lattice with a
// board, a yellow X and the lamp. Built round the waterline.
void AShipPier::BuildBuoys(int32 Count)
{
	for (UProceduralMeshComponent* Part : Marks) Part->DestroyComponent();
	Marks.Reset();
	if (Count == 0) return;
	const ss::Vec3 X(1, 0, 0), Z(0, 0, 1);
	const FLinearColor Yellow = Hex(0xf2c21a), Dark = Hex(0x222222);
	FBuild B;
	B.Tube(ss::Vec3(0, -0.5, 0), ss::Vec3(0, 0.7, 0), 1.25, 1.1, 16, true, Yellow);
	B.Tube(ss::Vec3(0, -1.2, 0), ss::Vec3(0, -0.5, 0), 0.8, 1.25, 16, false, Dark);
	for (int32 I = 0; I < 3; I++)
	{
		const double A = I / 3.0 * 2 * ss::kPi;
		B.Tube(ss::Vec3(std::cos(A) * 0.63, 0.65, std::sin(A) * 0.63), ss::Vec3(std::cos(A) * 0.27, 3.05, std::sin(A) * 0.27), 0.08, 0.06, 6, true, Yellow);
	}
	B.Box(ss::Vec3(0, 2.2, 0), X, 0.55, 0.45, Z, 0.04, Yellow);
	B.Box(ss::Vec3(0, 2.05, 0), X, 0.56, 0.06, Z, 0.05, Hex(0xf5f5f0));
	for (const double S : {-1.0, 1.0})
		B.Tube(ss::Vec3(-0.27 * S, 3.08, 0), ss::Vec3(0.27 * S, 3.62, 0), 0.07, 0.07, 6, true, Yellow);
	B.Tube(ss::Vec3(0, 3.67, 0), ss::Vec3(0, 3.93, 0), 0.13, 0.13, 8, true, Dark);
	for (int32 I = 0; I < Count; I++)
	{
		UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
		Part->SetupAttachment(RootComponent);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->RegisterComponent();
		Part->CreateMeshSection_LinearColor(0, B.Verts, B.Index, B.Normals, TArray<FVector2D>(), B.Colours, TArray<FProcMeshTangent>(), false, false);
		if (Material) Part->SetMaterial(0, Material);
		Marks.Add(Part);
	}
}

void AShipPier::Show(FShipSession& Session, ss::WaveSea& Sea)
{
	if (!Material) Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Land.M_Land"));
	FShipJob& Job = Session.Job;
	if (Built != Job.Changes)
	{
		Built = Job.Changes;
		BuildPier(Session);
		Rope->ClearAllMeshSections();
		if (Marks.Num() != Job.Buoys.Num()) BuildBuoys(Job.Buoys.Num());
	}
	// The marks ride the waves, leaning with the surface.
	for (int32 I = 0; I < Marks.Num() && I < Job.Buoys.Num(); I++)
	{
		FShipJob::FMarkBuoy& Buoy = Job.Buoys[I];
		Sea.shelter = Buoy.Shelter;
		const double H = Sea.SampleHeight(Buoy.X, Buoy.Z);
		const ss::Vec3 Up = ss::Vec3(Sea.SampleHeight(Buoy.X - 1.2, Buoy.Z) - Sea.SampleHeight(Buoy.X + 1.2, Buoy.Z), 2.4,
			Sea.SampleHeight(Buoy.X, Buoy.Z - 1.2) - Sea.SampleHeight(Buoy.X, Buoy.Z + 1.2)).Normalized();
		Marks[I]->SetWorldLocationAndRotation(ShipData::ToUE(Buoy.X, H - 0.3, Buoy.Z), FQuat::FindBetweenNormals(FVector::UpVector, ShipData::DirToUE(Up)));
		Buoy.Lamp = ss::Vec3(Buoy.X, H - 0.3, Buoy.Z) + Up * 3.8;
	}
	if (Job.Ropes.IsEmpty()) return;

	// Ends on board follow the boats as they are drawn, between the ticks.
	const auto Drawn = [&Session](const ss::LineEnd& End, ss::Vec3& At) {
		for (const FSimBoat& Boat : Session.Boats)
			if (Boat.Vessel.get() == End.body)
			{
				ss::Vec3 Pos;
				ss::Quat Q;
				Session.Pose(Boat, Pos, Q);
				At = Pos + End.r.Rotated(Q);
			}
	};
	// Round the first line's end, to keep the numbers small.
	ss::Vec3 Origin, Unused;
	Job.Ropes[0]->Ends(Origin, Unused);
	Origin.y = 0;
	Rope->SetWorldLocation(ShipData::ToUE(Origin));
	for (int32 R = 0; R < Job.Ropes.Num(); R++)
	{
		const ss::Line& Line = *Job.Ropes[R];
		ss::Vec3 A, Z;
		Line.Ends(A, Z);
		Drawn(Line.a, A);
		Drawn(Line.b, Z);
		const double Radius = Line.name == "Towline" ? 0.17 : 0.09;
		A -= Origin;
		Z -= Origin;
		const double D = (Z - A).Length();
		// A parabola as long as the line: L ~ d + 8 s^2 / (3 d).
		const double Sag = FMath::Min(std::sqrt(3 * D * FMath::Max(0.0, Line.length - D) / 8), D * 0.6);
		const double Load = Line.parted ? 0 : Line.Load();
		FLinearColor Colour = FMath::Lerp(Hex(0xe9e3d3), Hex(0xffa31a), FMath::Min(1.0, Load / 0.5));
		if (Load > 0.5) Colour = FMath::Lerp(Colour, Hex(0xff2a1a), FMath::Min(1.0, (Load - 0.5) / 0.4));

		FBuild B;
		ss::Vec3 Last = A;
		for (int32 I = 1; I <= kSegments; I++)
		{
			const double T = static_cast<double>(I) / kSegments;
			ss::Vec3 Next = A + (Z - A) * T;
			Next.y -= 4 * Sag * T * (1 - T);
			B.Tube(Last, Next, Radius, Radius, 5, false, Colour);
			Last = Next;
		}
		if (Rope->GetNumSections() <= R || !Rope->GetProcMeshSection(R) || Rope->GetProcMeshSection(R)->ProcVertexBuffer.Num() != B.Verts.Num())
		{
			Rope->CreateMeshSection_LinearColor(R, B.Verts, B.Index, B.Normals, TArray<FVector2D>(), B.Colours, TArray<FProcMeshTangent>(), false, false);
			if (Material) Rope->SetMaterial(R, Material);
		}
		else Rope->UpdateMeshSection_LinearColor(R, B.Verts, B.Normals, TArray<FVector2D>(), B.Colours, TArray<FProcMeshTangent>(), false);  // as made: no sRGB conversion
	}
}
