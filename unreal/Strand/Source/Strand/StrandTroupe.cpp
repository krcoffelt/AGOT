#include "StrandTroupe.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "StrandAnim.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandCast, Log, All);

namespace
{
constexpr float LongDead = 50.f;      // seconds; marks someone who was already lying there when their body was handed out
float Smooth(float A, float B, float V) { return FMath::SmoothStep(A, B, V); }
bool IsSoldier(FName Role) { const FString S = Role.ToString(); return S.StartsWith(TEXT("wardens_")) || S.StartsWith(TEXT("levy_")); }
void Lay(UStrandAnim& A, const FStrandLoadedMove& M, float Seconds, float Weight, float Legs = 1.f) { if (M.Clip && Weight > 0.01f) { FStrandLayer& L = A.Layers.AddDefaulted_GetRef(); L.Clip = M.Clip; L.Seconds = Seconds; L.Weight = FMath::Min(1.f, Weight); L.Legs = Legs; } }
}

void FStrandTroupe::Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep)
{
	Owner = InOwner; const UStrandCast& Settings = *GetDefault<UStrandCast>(); Limit = Settings.CloseBodies; LimpLimit = Settings.Ragdolls; Looks.Reset(); ByRole.Reset();
	auto Hold = [&Keep](UObject* O) { if (O) Keep.AddUnique(O); };
	auto Load = [&Hold](const FStrandMove& M) { FStrandLoadedMove R; R.Clip = M.Clip.LoadSynchronous(); Hold(R.Clip); R.From = M.From; R.To = M.To; R.Hit = FMath::Clamp(M.Contact, FMath::Min(M.From, M.To), FMath::Max(M.From, M.To)); if (R.Clip) R.Seconds = FMath::Max(0.01f, R.Clip->GetPlayLength()); return R; };
	auto LoadAll = [&Load](const TArray<FStrandMove>& From, TArray<FStrandLoadedMove>& To) { for (const FStrandMove& M : From) { const FStrandLoadedMove R = Load(M); if (R.Clip) To.Add(R); } };
	for (const FStrandLook& D : Settings.Looks)
	{
		const FStrandMoves* M = Settings.MovesOf(D); FStrandLoadedLook L; L.Def = D; L.Blueprint = D.Blueprint.LoadSynchronous(); L.Body = D.Body.LoadSynchronous(); Hold(L.Blueprint); Hold(L.Body);
		if (!M || (!L.Blueprint && !L.Body)) { UE_LOG(LogStrandCast, Error, TEXT("%s is left out: %s. Check Project Settings > Game > Strand Cast."), *D.Name.ToString(), M ? TEXT("its Blueprint or Body did not load") : TEXT("it names a set of moves that does not exist")); continue; }
		for (const TSoftObjectPtr<USkeletalMesh>& P : D.Parts) if (USkeletalMesh* Part = P.LoadSynchronous()) { Hold(Part); L.Parts.Add(Part); }
		for (const FStrandHeld& H : D.Held) if (UStaticMesh* Thing = H.Mesh.LoadSynchronous()) { Hold(Thing); L.Held.Emplace(Thing, H); }
		L.Idle = Load(M->Idle); L.Walk = Load(M->Walk); L.Run = Load(M->Run); L.Block = Load(M->Block); L.Dodge = Load(M->Dodge); L.Ride = Load(M->Ride); L.Fly = Load(M->Fly); L.Glide = Load(M->Glide); L.Dive = Load(M->Dive); L.Breathe = Load(M->Breathe); L.Finish = Load(M->Finish); L.Ready = Load(M->Ready); L.Back = Load(M->Back); L.StrafeL = Load(M->StrafeL); L.StrafeR = Load(M->StrafeR);
		LoadAll(M->Attacks, L.Attacks); LoadAll(M->Deaths, L.Deaths); LoadAll(M->Hits, L.Hits); LoadAll(M->Parries, L.Parries); LoadAll(M->Downs, L.Downs); LoadAll(M->Rises, L.Rises); L.WalkStride = FMath::Max(0.2f, M->WalkStride); L.RunStride = FMath::Max(0.2f, M->RunStride); L.BackStride = M->BackStride > 0.f ? M->BackStride : L.WalkStride; L.SideStride = M->SideStride > 0.f ? M->SideStride : L.WalkStride; L.Waist = M->Waist; L.Chest = M->Chest; L.Head = M->Head;
		if (!L.Run.Clip) { L.Run = L.Walk; L.RunStride = L.WalkStride; } if (!L.Walk.Clip) { L.Walk = L.Run; L.WalkStride = L.RunStride; } if (!L.Glide.Clip) L.Glide = L.Fly; if (!L.Fly.Clip) L.Fly = L.Glide; if (!L.Dive.Clip) L.Dive = L.Glide;
		const int32 Id = Looks.Add(MoveTemp(L)); for (const FName Role : D.Roles) ByRole.FindOrAdd(Role).AddUnique(Id);
	}
	UE_LOG(LogStrandCast, Log, TEXT("%d outside characters are ready for %d roles."), Looks.Num(), ByRole.Num());
}
int32 FStrandTroupe::LookFor(FName Role, float Seed) const { const TArray<int32>* L = ByRole.Find(Role); return L ? (*L)[FMath::Min(L->Num() - 1, int32(FMath::Frac(Seed * 53.f) * L->Num()))] : INDEX_NONE; }

bool FStrandTroupe::Make(int32 Look, FStrandBody& Out)
{
	const FStrandLoadedLook& L = Looks[Look]; UWorld* World = Owner ? Owner->GetWorld() : nullptr; if (!World) return false;
	FActorSpawnParameters How; How.Owner = Owner; How.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn; How.ObjectFlags |= RF_Transient;
	AActor* A = World->SpawnActor<AActor>(L.Blueprint ? L.Blueprint : AActor::StaticClass(), FTransform(FVector(0, 0, -1e5)), How); if (!A) return false;
	USkeletalMeshComponent* Mesh = nullptr;
	if (L.Blueprint)
	{
		TInlineComponentArray<USkeletalMeshComponent*> All(A); for (USkeletalMeshComponent* C : All) if (C->GetFName() == L.Def.BodyPart) Mesh = C; if (!Mesh && All.Num()) Mesh = All[0];
		if (!Mesh) { UE_LOG(LogStrandCast, Error, TEXT("%s: its Blueprint has no skeletal mesh to animate"), *L.Def.Name.ToString()); A->Destroy(); return false; }
	}
	else
	{
		USceneComponent* Root = NewObject<USceneComponent>(A); A->SetRootComponent(Root); Root->RegisterComponent();
		auto Add = [A](USkeletalMesh* What, USceneComponent* To) { USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(A); C->SetupAttachment(To); C->SetSkeletalMesh(What); C->RegisterComponent(); return C; };
		Mesh = Add(L.Body, Root); for (USkeletalMesh* P : L.Parts) Add(P, Mesh)->SetLeaderPoseComponent(Mesh);
	}
	for (const TPair<UStaticMesh*, FStrandHeld>& H : L.Held) { UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A); C->SetupAttachment(Mesh, H.Value.Socket); C->SetStaticMesh(H.Key); C->SetRelativeTransform(H.Value.Offset); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->RegisterComponent(); }
	A->SetActorEnableCollision(false); A->SetActorScale3D(A->GetActorScale3D() * L.Def.Size);
	Mesh->SetAnimInstanceClass(UStrandAnim::StaticClass()); Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Out = FStrandBody(); Out.Actor = A; Out.Mesh = Mesh; Out.Anim = Cast<UStrandAnim>(Mesh->GetAnimInstance()); Out.Look = Look; Out.MeshRest = Mesh->GetRelativeTransform();
	if (!Out.Anim) { UE_LOG(LogStrandCast, Error, TEXT("%s could not be animated"), *L.Def.Name.ToString()); A->Destroy(); return false; }
	Out.Anim->Waist = L.Waist; Out.Anim->Chest = L.Chest; Out.Anim->Head = L.Head; Show(Out, false); return true;
}
void FStrandTroupe::Show(FStrandBody& B, bool bShow)
{
	if (!IsValid(B.Actor)) return; if (B.bLimp) { B.bLimp = false; --Limp; B.Mesh->SetSimulatePhysics(false); B.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision); B.Actor->SetActorEnableCollision(false); if (USceneComponent* Root = B.Actor->GetRootComponent(); Root && Root != B.Mesh) B.Mesh->AttachToComponent(Root, FAttachmentTransformRules::KeepRelativeTransform); B.Mesh->SetRelativeTransform(B.MeshRest); }
	B.Actor->SetActorHiddenInGame(!bShow); B.Actor->SetActorTickEnabled(bShow); B.Mesh->bPauseAnims = false; B.bStill = false; B.bNew = true;
	TInlineComponentArray<USkeletalMeshComponent*> All(B.Actor); for (USkeletalMeshComponent* C : All) { C->SetComponentTickEnabled(bShow); if (bShow) C->ForceClothNextUpdateTeleportAndReset(); }
}
void FStrandTroupe::Release()
{
	for (FStrandBody& B : Bodies) if (B.Who != INDEX_NONE) { B.Who = INDEX_NONE; Show(B, false); }
	for (TPair<int32, FStrandBody>& S : Stars) if (S.Value.Who != INDEX_NONE) { S.Value.Who = INDEX_NONE; Show(S.Value, false); }
	BodyOf.Reset();
}
void FStrandTroupe::Warm()
{
	TArray<int32> Soldiers; for (const TPair<FName, TArray<int32>>& R : ByRole) if (IsSoldier(R.Key)) for (const int32 L : R.Value) Soldiers.AddUnique(L);
	if (!Soldiers.Num() || Bodies.Num() >= Limit) return; FStrandBody B; if (Make(Soldiers[NextWarm++ % Soldiers.Num()], B)) Bodies.Add(B);
}

void FStrandTroupe::Embody(TArray<FStrandNear>& Near, int32 Soldiers)
{
	if (BodyOf.Num() != Soldiers) BodyOf.Init(INDEX_NONE, Soldiers);
	for (FStrandNear& N : Near) if (BodyOf[N.Who] != INDEX_NONE) N.Cost *= 0.8f;      // whoever has a body keeps it unless someone is clearly closer
	Near.Sort([](const FStrandNear& A, const FStrandNear& B) { return A.Cost < B.Cost; }); if (Near.Num() > Limit) Near.SetNum(Limit);
	TSet<int32> Chosen; for (const FStrandNear& N : Near) Chosen.Add(N.Who);
	for (FStrandBody& B : Bodies) if (B.Who != INDEX_NONE && !Chosen.Contains(B.Who)) { BodyOf[B.Who] = INDEX_NONE; B.Who = INDEX_NONE; Show(B, false); }
	int32 Made = 0;
	for (const FStrandNear& N : Near)
	{
		if (BodyOf[N.Who] != INDEX_NONE) continue;
		int32 Free = Bodies.IndexOfByPredicate([&N](const FStrandBody& B) { return B.Who == INDEX_NONE && B.Look == N.Look; });
		if (Free == INDEX_NONE)
		{
			if (Made >= 2) continue; ++Made;      // two new bodies a frame at most, so that a crowd arriving does not stall it; the rest wait as crowd
			FStrandBody Fresh; if (!Make(N.Look, Fresh)) continue;
			Free = Bodies.Num() < Limit * 2 ? INDEX_NONE : Bodies.IndexOfByPredicate([](const FStrandBody& B) { return B.Who == INDEX_NONE; });
			if (Free == INDEX_NONE) Free = Bodies.Add(Fresh); else { Bodies[Free].Actor->Destroy(); Bodies[Free] = Fresh; }
		}
		Bodies[Free].Who = N.Who; BodyOf[N.Who] = Free; Show(Bodies[Free], true);
	}
}
void FStrandTroupe::Play(int32 Body, const FStrandMoment& M, float Dt, float Clock) { Play(Bodies[Body], M, Dt, Clock); }

FStrandBody* FStrandTroupe::Star(int32 Slot, FName Role)
{
	const int32 Look = LookFor(Role, 0.f); if (Look == INDEX_NONE) return nullptr;
	FStrandBody* B = Stars.Find(Slot); if (B && B->Look != Look) { B->Actor->Destroy(); Stars.Remove(Slot); B = nullptr; }
	if (!B) { FStrandBody Fresh; if (!Make(Look, Fresh)) return nullptr; B = &Stars.Add(Slot, Fresh); }
	if (B->Who == INDEX_NONE) { B->Who = Slot; Show(*B, true); } return B;
}
void FStrandTroupe::HideStar(int32 Slot) { if (FStrandBody* B = Stars.Find(Slot)) if (B->Who != INDEX_NONE) { B->Who = INDEX_NONE; Show(*B, false); } }

// The physics takes over a falling body, if it has a physics asset and there is solid ground below it.
bool FStrandTroupe::GoLimp(FStrandBody& B, const FVector& Push)
{
	if (Limp >= LimpLimit || !B.Mesh->GetPhysicsAsset()) return false;
	FHitResult Under; FCollisionQueryParams Skip; Skip.AddIgnoredActor(B.Actor); if (!B.Actor->GetWorld()->LineTraceSingleByObjectType(Under, B.Last + FVector(0, 0, 100), B.Last - FVector(0, 0, 100), FCollisionObjectQueryParams(ECC_WorldStatic), Skip)) return false;
	B.Actor->SetActorEnableCollision(true); B.Mesh->SetCollisionProfileName(TEXT("Ragdoll")); B.Mesh->SetSimulatePhysics(true); B.Mesh->SetAllPhysicsLinearVelocity(B.Velocity + Push * 0.5); B.Mesh->AddImpulse(Push, B.Anim->Chest, true); B.bLimp = true; ++Limp; return true;
}
void FStrandTroupe::Play(FStrandBody& B, const FStrandMoment& M, float Dt, float Clock)
{
	if (!B.Actor || !B.Anim) return; const FStrandLoadedLook& L = Looks[B.Look]; UStrandAnim& A = *B.Anim;
	if (B.bLimp) { if (M.Dead > 0.f) { B.DeadFor += Dt; if (B.DeadFor > 5.f && B.DeadFor - Dt <= 5.f) B.Mesh->PutAllRigidBodiesToSleep(); return; } Show(B, true); }      // the player rises again
	FRotator Facing(0.f, M.Heading + L.Def.Turn, 0.f); if (M.Dead > 0.f && !L.Deaths.Num()) Facing.Roll = 88.f * M.Dead * M.Dead;      // no clip for falling: tip over
	const FRotator Heading(0.f, M.Heading, 0.f); const FVector Moved = M.Spot - B.Last, Ahead = Heading.RotateVector(FVector(0, 1, 0)), Left = Heading.RotateVector(FVector(1, 0, 0)); const float Jump = float(Moved.Size2D()) / 100.f;
	const FVector Thrown = Ahead * FMath::Cos(M.Fall) + Left * FMath::Sin(M.Fall); const float Knock = FMath::Max3(M.Stagger, M.Down, M.Dead);
	if (B.bNew || Jump > 3.f) { B.Speed = 0; B.Cycle = M.Seed; B.Loose = B.Flinch = 0; B.WasHealth = M.Health; B.WasAttack = B.WasDraw = 0; B.DeadFor = M.Dead >= 1.f ? LongDead : 0.f; B.Swing = int32(M.Seed * 97.f); B.Lean = B.LeanSpeed = B.Velocity = FVector::ZeroVector; B.WasKnock = Knock; B.bNew = false; if (B.bStill) { B.Mesh->bPauseAnims = false; B.bStill = false; } }
	else if (Dt > 0.f)
	{
		// feet follow the ground actually covered, backwards when there is no clip for backing away
		const FVector Now = Moved / Dt, Surge = (Now - B.Velocity) / Dt; B.Velocity = FMath::VInterpTo(B.Velocity, Now, Dt, 12.f); const float Ways = FVector::DotProduct(Moved, Ahead) < -0.3 * Moved.Size2D() && !L.Back.Clip ? -1.f : 1.f;
		B.Speed = FMath::FInterpTo(B.Speed, Jump / Dt, Dt, 10.f); const float Pace = 1.f / FMath::Max(1.f, float(B.Velocity.Size2D())), On = float(FVector::DotProduct(B.Velocity, Ahead)) * Pace, Off = FMath::Abs(float(FVector::DotProduct(B.Velocity, Left))) * Pace;
		float Stride = FMath::Lerp(L.WalkStride, L.RunStride, Smooth(2.2f, 3.8f, B.Speed) * Smooth(0.2f, 0.7f, On)); if (L.Back.Clip) Stride = FMath::Lerp(Stride, L.BackStride, Smooth(0.3f, 0.8f, -On)); if (L.StrafeL.Clip && L.StrafeR.Clip) Stride = FMath::Lerp(Stride, L.SideStride, Smooth(0.45f, 0.85f, Off));      // weighed as the clips are below
		B.Cycle = FMath::Frac(B.Cycle + Ways * Jump / Stride + 1.f);
		// the torso hangs on a spring: it lags when the feet start or stop, and a blow snaps it the way the force went
		FVector Want = FVector(Surge.X, Surge.Y, 0).GetClampedToMaxSize(900.f) * 0.00022 + FVector(B.Velocity.X, B.Velocity.Y, 0) * 0.00022;
		if (Knock > 0.f && Knock < B.WasKnock - 0.2f) B.WasKnock = 0.f; if (Knock > 0.f && B.WasKnock <= 0.f) B.LeanSpeed += Thrown * 4.2; B.WasKnock = Knock; if (M.Parry > 0.42f && M.Parry < 0.42f + Dt * 1.5f) B.LeanSpeed -= Ahead * 1.6;
		const float H = FMath::Min(Dt, 0.02f); B.LeanSpeed += ((Want - B.Lean) * 130.0 - B.LeanSpeed * 13.0) * H; B.Lean = (B.Lean + B.LeanSpeed * H).GetClampedToMaxSize(0.6f);
	}
	B.Last = M.Spot; B.Actor->SetActorLocationAndRotation(M.Spot, Facing, false, nullptr, ETeleportType::TeleportPhysics); if (B.bStill && M.Dead > 0.f) return;
	if (B.bStill) { B.Mesh->bPauseAnims = false; B.bStill = false; }

	const float Free = 1.f - FMath::Clamp(FMath::Max(M.Down > 0.f ? 1.f : 0.f, M.Dead * 6.f), 0.f, 1.f); A.Lean = Facing.UnrotateVector(B.Lean) * Free; A.Look = FMath::FInterpTo(A.Look, M.Rise > 0.f ? 0.f : -FMath::Clamp(FMath::UnwindRadians(M.Look), -0.9f, 0.9f) * Free, Dt, 7.f);
	const float Walk = Smooth(0.15f, 1.f, B.Speed), Run = Smooth(2.2f, 3.8f, B.Speed), Breath = FMath::Frac(Clock / L.Idle.Seconds + M.Seed * 7.f), Standing = 1.f - Walk;
	const float Over = 1.f / FMath::Max(1.f, float(B.Velocity.Size2D())), Forth = float(FVector::DotProduct(B.Velocity, Ahead)) * Over, Aside = float(FVector::DotProduct(B.Velocity, Left)) * Over;
	A.Layers.Reset(); Lay(A, L.Idle, L.Idle.At(Breath), 1.f); Lay(A, L.Ready, L.Ready.At(FMath::Frac(Clock / L.Ready.Seconds + M.Seed * 7.f)), M.Ready); Lay(A, L.Walk, L.Walk.At(B.Cycle), Walk); Lay(A, L.Back, L.Back.At(B.Cycle), Walk * Smooth(0.3f, 0.8f, -Forth));
	const FStrandLoadedMove& Side = Aside > 0.f ? L.StrafeL : L.StrafeR; Lay(A, Side, Side.At(B.Cycle), Walk * Smooth(0.45f, 0.85f, FMath::Abs(Aside))); Lay(A, L.Run, L.Run.At(B.Cycle), Run * Smooth(0.2f, 0.7f, Forth));
	if (M.Health < B.WasHealth - 0.001f) B.Flinch = 1.f; B.WasHealth = M.Health; B.Flinch = FMath::Max(0.f, B.Flinch - Dt * 2.2f);
	if (M.Attack > 0.f && B.WasAttack <= 0.f) ++B.Swing; B.WasAttack = M.Attack;
	if (B.WasDraw > 0.f && M.Draw <= 0.f && M.Dead <= 0.f) B.Loose = 1.f; B.WasDraw = M.Draw; B.Loose = FMath::Max(0.f, B.Loose - Dt * 1.8f);

	// lists by the way a man is thrown: backward, forward, left, right; a list of two has only the first pair
	const float F = FMath::UnwindRadians(M.Fall); const int32 Way = FMath::Abs(F) > 2.36f ? 0 : FMath::Abs(F) < 0.79f ? 1 : F > 0.f ? 2 : 3;
	auto By = [&](const TArray<FStrandLoadedMove>& From) -> const FStrandLoadedMove& { static const FStrandLoadedMove None; return !From.Num() ? None : From.Num() >= 4 ? From[Way] : From.Num() >= 2 ? From[FMath::Abs(F) < UE_HALF_PI ? 1 : 0] : From[0]; };
	if (M.Dead > 0.f)
	{
		B.DeadFor += Dt; if (B.DeadFor < 0.3f && M.Dead > 0.1f && GoLimp(B, Thrown * 260.f + FVector(0, 0, 40))) { B.DeadFor = 0.3f; return; }
		if (!L.Deaths.Num()) return; const FStrandLoadedMove& D = By(L.Deaths); const float Long = FMath::Max(0.1f, FMath::Abs(D.To - D.From) * D.Seconds);
		Lay(A, D, D.At(B.DeadFor / Long), B.DeadFor / 0.15f); if (B.DeadFor > (B.DeadFor >= LongDead ? LongDead : Long) + 0.5f) { B.bStill = true; B.Mesh->bPauseAnims = true; } return;
	}
	B.DeadFor = 0;
	if (M.Down > 0.f || M.Rise > 0.f)
	{
		const FStrandLoadedMove &D = By(L.Downs.Num() ? L.Downs : L.Deaths), &R = By(L.Rises); if (M.Down > 0.f) Lay(A, D, D.At(M.Down * 2.6f), M.Down * 12.f); else if (R.Clip) Lay(A, R, R.At(M.Rise), (1.f - M.Rise) * 6.f); else Lay(A, D, D.At(1.f - M.Rise), (1.f - M.Rise) * 6.f); return;
	}
	Lay(A, L.Block, L.Block.At(FMath::Frac(Clock / L.Block.Seconds + M.Seed)), M.Guard, Standing);
	auto Ends = [](float T, float Sharp) { return FMath::Min(T, 1.f - T) * Sharp; };
	if (L.Attacks.Num())
	{
		const FStrandLoadedMove& S = M.bLow && L.Finish.Clip ? L.Finish : L.Attacks[(M.Swing >= 0 ? M.Swing : B.Swing) % L.Attacks.Num()], &Shot = L.Attacks[0];
		if (M.Draw > 0.f) Lay(A, Shot, FMath::Lerp(Shot.From, Shot.Hit, M.Draw) * Shot.Seconds, M.Draw * 5.f, Standing);
		else if (M.Attack > 0.f && M.bBow) Lay(A, Shot, FMath::Lerp(Shot.Hit, Shot.To, M.Attack) * Shot.Seconds, Ends(M.Attack, 7.f), Standing);
		else if (M.Attack > 0.f) Lay(A, S, S.Blow(M.Attack), Ends(M.Attack, 8.f), Standing);
		else if (B.Loose > 0.f) Lay(A, Shot, FMath::Lerp(Shot.To, Shot.Hit, B.Loose) * Shot.Seconds, B.Loose * 4.f, Standing);
	}
	if (M.Parry > 0.f) { const FStrandLoadedMove& P = L.Parries.Num() ? L.Parries[FMath::Max(0, M.Swing) % L.Parries.Num()] : L.Block; Lay(A, P, L.Parries.Num() ? P.Blow(M.Parry) : P.At(0.5f), Ends(M.Parry, 8.f), Standing); }
	if (L.Hits.Num()) { const FStrandLoadedMove& H = By(L.Hits); if (M.Stagger > 0.f) Lay(A, H, H.At(M.Stagger), FMath::Min(M.Stagger * 14.f, (1.f - M.Stagger) * 5.f), Standing); else if (M.Attack <= 0.f && M.Parry <= 0.f) Lay(A, H, H.At(1.f - B.Flinch), FMath::Min(B.Flinch * 3.f, (1.f - B.Flinch) * 10.f), Standing); }
	if (M.Dodge > 0.f) Lay(A, L.Dodge, L.Dodge.At(1.f - M.Dodge), Ends(M.Dodge, 8.f));
}

void FStrandTroupe::PlayDragon(FStrandBody& B, const FTransform& Chest, float Fly, float FlyWeight, float DiveWeight, float BreatheWeight, float Clock)
{
	if (!B.Actor || !B.Anim) return; const FStrandLoadedLook& L = Looks[B.Look]; UStrandAnim& A = *B.Anim; const FQuat Turn = Chest.GetRotation() * FRotator(0.f, L.Def.Turn, 0.f).Quaternion();
	B.Actor->SetActorLocationAndRotation(Chest.GetLocation() - Turn.RotateVector(FVector(0, 0, L.Def.ChestHeight * 100.f)), Turn, false, nullptr, ETeleportType::TeleportPhysics);
	A.Layers.Reset(); Lay(A, L.Glide, L.Glide.At(FMath::Frac(Clock / L.Glide.Seconds)), 1.f); Lay(A, L.Dive, L.Dive.At(FMath::Frac(Clock / L.Dive.Seconds)), DiveWeight); Lay(A, L.Fly, L.Fly.At(Fly), FlyWeight); Lay(A, L.Breathe, L.Breathe.At(FMath::Frac(Clock / L.Breathe.Seconds)), BreatheWeight, 0.f);
}
void FStrandTroupe::PlayRider(FStrandBody& R, const FStrandBody& Dragon, float Clock)
{
	if (!R.Actor || !R.Anim || !Dragon.Mesh) return; const FStrandLoadedLook& L = Looks[R.Look]; const FName Seat = Looks[Dragon.Look].Def.Seat; const FTransform At = Dragon.Mesh->GetSocketTransform(Dragon.Mesh->DoesSocketExist(Seat) ? Seat : NAME_None);
	R.Actor->SetActorLocationAndRotation(At.GetLocation() + Dragon.Actor->GetActorQuat().RotateVector(Looks[Dragon.Look].Def.SeatOffset), Dragon.Actor->GetActorQuat() * FRotator(0.f, L.Def.Turn - Looks[Dragon.Look].Def.Turn, 0.f).Quaternion(), false, nullptr, ETeleportType::TeleportPhysics);
	const FStrandLoadedMove& M = L.Ride.Clip ? L.Ride : L.Idle; R.Anim->Layers.Reset(); Lay(*R.Anim, M, M.At(FMath::Frac(Clock / M.Seconds)), 1.f);
}
