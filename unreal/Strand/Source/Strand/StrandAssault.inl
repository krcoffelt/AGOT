// Shared controls. The test driver supplies intentions to the same fighter as the player.
void AStrandBattle::SiegeInput(FHeroInput& In,float Dt)
{
    FSiege& S=*Story;
    if(!Fighter) { if(!bDemo) S.AirInput(*Dragons[0],In,Dt); return; }
    auto& F=*Fighter;
    FSiegeKey Keys;
    if(bDemo)
    {
        const auto P=F.Pos;
        const auto& L=S.Ladders[0];
        const EDeck Deck=S.Feet[Sim->Player].Deck;
        FVec Target=P;
        if(Deck==EDeck::Ladder) In.Forward=1;
        else if(Deck==EDeck::Walk && (!S.Side || S.Stage>=5))
        {
            Target={-27,19,639};
            if(FMath::Abs(P.X+27)<1.55f) Target.Z=663;
        }
        else if(Deck==EDeck::Stair) Target={-27,11,661};
        else if(Deck==EDeck::Ground)
        {
            if(S.Stage==9)
            {
                Target=P.Z>649?FVec{0,11,645}:FVec{0,1,582};
                Keys.Use=P.Z<652;
            }
            else if(P.Z>=640)
            {
                Target=FMath::Abs(P.X)>4 && P.Z<666?FVec{0,11,660}:Market;
                Keys.Use=(S.Stage==6 && P.Z>682) || S.Stage==7;
            }
            else if(S.Stage>=6) Target=FMath::Abs(P.X)>2?FVec{0,11,620}:FVec{0,11,662};
            else
            {
                Target={L.X,11,L.Z-.8f};
                Keys.Use=S.Stage>1 && (L.Raise<1 || (TourTicks%3)==0);
            }
        }
        const auto V=Target-P;
        if(V.X*V.X+V.Z*V.Z>.48f)
        {
            In.LookYaw=FMath::UnwindRadians(FMath::Atan2(V.X,V.Z)-F.LookYaw);
            In.Forward=1; In.bRun=true;
        }
        In.bAttack=S.Stage>=4 && S.Stage<9 && FMath::Frac(Clock)<.65f;
    }
    else if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {
        Keys.Use=PC->IsInputKeyDown(EKeys::R)||PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom);
        Keys.Cancel=PC->WasInputKeyJustPressed(EKeys::X)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left);
        Keys.Next=PC->WasInputKeyJustPressed(EKeys::Tab)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top);
        Keys.Alt=PC->IsInputKeyDown(EKeys::LeftControl)||PC->IsInputKeyDown(EKeys::Gamepad_RightShoulder);
        Keys.Fire=In.bAttack;
    }
    S.Input(F,In,Keys,Dt);
}
void AStrandBattle::SiegeView(FVec& Want,FVec& Look,float& Fov)
{
    const FSiege& S=*Story;
    if(!bDemo)
    {
        if(!Fighter) return;
        if(S.Mounted) Want.Y+=1.18f;
        if(S.Engine) {Want={50,21.4f,633}; Look=(S.Aim-Want).Unit();Fov=52;return;}
        float T;
        FVec Head=Fighter->Pos+FVec{0,S.Mounted?2.8f:1.64f,0};
        if(!bFirstPerson && S.Block(Head,Want,T)) Want=Head+(Want-Head)*FMath::Max(.05f,T-.08f);
        return;
    }
    bSnap=LastStage!=S.Stage;
    const float Z=S.Ladders[0].Z,A=S.Age;
    auto ShotAt=[&](FVec P,FVec To,float LensAngle=76.f){ Want=P; Look=(To-P).Unit(); Fov=LensAngle; };
    switch(S.Stage)
    {
    case 1: if(S.Side) ShotAt({-42,22,640},{-34,12,601});else ShotAt({-45,4,469+A*.6f},{-38,2,492}); break;
    case 2: ShotAt({-44,HeightAt(-44,Z-8)+4,Z-8},{-37,HeightAt(-37,Z)+2,Z+3});break;
    case 3: ShotAt({-47,10,551+A*.4f},{-33,4,579},67);break;
    case 4: {
        float H=FMath::Clamp(12+(A-5.f)*1.6f,12.f,20.f);
        if(Fighter && !S.Side && A<13) H=Fighter->Pos.Y+1.1f;
        ShotAt({-42.4f,H+.6f,624},{-38,H,630},58);break;
    }break;
    case 5: ShotAt({-25,24,599},{0,18,626});break;
    case 6: ShotAt({-2.1f,14,643+FMath::Clamp((A-16)*3,0.f,18.f)},{1,13,632},73);break;
    case 7: ShotAt({9,17,353},{35,22,410},78);break;
    case 8: ShotAt({-6,16,655+A*.19f},{3,16,692});break;
    default:
        if(Fighter) {auto P=Fighter->Pos; ShotAt(P+FVec{.8f,3.05f,4},P+FVec{0,1.15f,-5});}
        break;
    }
}
void AStrandBattle::Measure(double Crowd)
{
    const double T=FPlatformTime::Seconds();
    const int N=Story?(Story->Done?10:Story->Stage):1;
    if(LastTime && N==LastStage) {Frames.Add(float(1000*(T-LastTime))); CrowdMs.Add(float(Crowd));}
    LastTime=T;
    if(N!=LastStage || Frames.Num()>=300)
    {
        if(Frames.Num())
        {
            Frames.Sort(); CrowdMs.Sort(); float Sum=0; int Slow=0;
            for(float V:Frames) {Sum+=V; Slow+=V>50;}
            int I=Frames.Num()*95/100;
            UE_LOG(LogTemp,Display,TEXT("WATCH phase=%d n=%d mean=%.2f p95=%.2f max=%.2f over50=%d crowd95=%.2f rssMiB=%llu"),
                    LastStage,Frames.Num(),Sum/Frames.Num(),Frames[I],Frames.Last(),Slow,CrowdMs[I],uint64(FPlatformMemory::GetStats().UsedPhysical>>20));
            Frames.Reset(); CrowdMs.Reset();
        }
        LastStage=N;
    }
    if(!Story) return;
    auto& S=*Story;
    const float A=S.Age;
    if(++TourTicks%100==0 || A<.06f || (N==10 && SiegeShot!=10))
    {
        FVec P=Fighter?Fighter->Pos:S.Sky[0].At;
        UE_LOG(LogTemp,Display,TEXT("SIEGE %.1f phase=%d age=%.1f hero=%d pos=%.1f,%.1f,%.1f count=%d deck=%d crest=%d doors=%.2f ram=%.2f saved=%d lost=%d recovered=%d districts=%d routes=%d"),
            Sim->Time,N,A,HeroIndex,P.X,P.Y,P.Z,Sim->Count,int(S.Feet[Sim->Player].Deck),S.Ladders[0].Over,S.BurnDoor,S.RamWork,S.Saved,S.Lost,S.Recovered,S.SavedBlocks(),S.Exits);
    }
    constexpr float When[]={0,4,12,10.7f,8.85f,18.2f,17,8,32,2.5f,0};
    if(N>SiegeShot && A>=When[N] && !(bFilm && (N==4||N==6||N==9)))
    {
        FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Siege%d_%02d.png"),HeroIndex,N),true,false);
        SiegeShot=N;
    }
    else if(bFilm && ((N==4 && A<14)||(N==6 && A>=13 && A<23)||(N==9 && A<16)))
    {
        const FString Dir=FPaths::ProjectSavedDir()/TEXT("SiegeReel");
        IFileManager::Get().MakeDirectory(*Dir,true);
        FScreenshotRequest::RequestScreenshot(Dir/FString::Printf(TEXT("%04d.png"),Film++),true,false);
    }
    if(N==10 && ++EndAge>=30) FPlatformMisc::RequestExit(false);
}

void AStrandBattle::BuildSiege()
{
    const TCHAR* Pieces[]={TEXT("ladder"),TEXT("steps"),TEXT("walk"),TEXT("ram"),TEXT("horse"),TEXT("leg"),TEXT("shelter"),TEXT("engine"),TEXT("black"),TEXT("green"),TEXT("beam"),TEXT("civil"),TEXT("ditch"),TEXT("tent"),TEXT("wall"),TEXT("wreck"),TEXT("bolt"),TEXT("inn"),TEXT("forge"),TEXT("sept"),TEXT("stakes"),TEXT("cover"),TEXT("climber"),TEXT("limb")};
    constexpr int Caps[]={2,2,1,1,64,248,1,1,32,20,1,74,9,32,12,2,1,1,1,1,9,2,8,64};
    auto* M=StrandAssets::Material(TEXT("M_FieldTown"));
    // The static kit loads first. Only allocate the old dynamic stand-ins on
    // workstations where these Nanite assets have yet to be imported.
    const bool RefugeKit=FindObject<UStaticMesh>(nullptr,TEXT("/Game/Strand/Town/SM_market_refuge.SM_market_refuge")) != nullptr;
    const bool CampKit=FindObject<UStaticMesh>(nullptr,TEXT("/Game/Strand/Town/SM_tent_a.SM_tent_a")) != nullptr;
    const bool MarketKit=FindObject<UStaticMesh>(nullptr,TEXT("/Game/Strand/Town/SM_market_inn.SM_market_inn"))
        && FindObject<UStaticMesh>(nullptr,TEXT("/Game/Strand/Town/SM_market_forge.SM_market_forge"))
        && FindObject<UStaticMesh>(nullptr,TEXT("/Game/Strand/Town/SM_market_sept.SM_market_sept"));
    for(int K=0;K<UE_ARRAY_COUNT(Pieces);++K)
    {
        if ((K==6 && RefugeKit) || (K==13 && CampKit) || (K>=17 && K<=19 && MarketKit)) continue;
        auto* Asset=StrandAssets::LoadMesh(this,{FString::Printf(TEXT("field_siege_%s_lod0.smesh"),Pieces[K])},M);
        Keep.Add(Asset); if(Asset) MakePool(Props[K],Asset,M,Caps[K],K!=12);
    }
}
void AStrandBattle::DrawSiege()
{
    auto& S=*Story;
    static const float V[6]={};
    auto Put=[&](int I,float X,float Y,float Z,float Angle=0,float Tilt=0){
        if(Props[I].Mesh) Props[I].Add(ToUnreal(X,Y,Z),V,FQuat(FVector::UpVector,Angle)*FQuat(FVector::ForwardVector,Tilt));};
    Put(2,0,19,637); Put(6,-40,11,688); Put(7,50,19,635);
    if(Props[17].Mesh) { Put(17,-25,11,701); Put(18,27,11,680); Put(19,-60,11,675); }
    if(!S.Broken) Put(10,0,12.55f+2*S.Lift,636);
    if(S.Built) Put(15,0,11,675);
    if(S.Rubble) Put(15,-7,11,686);
    Put(21,-33,HeightAt(-33,538),538);Put(21,35,HeightAt(35,550),550);
    for(int K=0;K<9;++K)
    {
        float X=-56+K*14;
        Put(12,X,HeightAt(X,Ditch)+.055f,Ditch);
        Put(20,94+8*K,11,631);
    }
    for(int I:{-1,1})
    {
        Put(1,I*27,11,658);
        for(int K=0;K<5 && S.Timber>0;++K) Put(14,I*(20+K*11),19,633);
        for(int K=0;K<4;++K) Put(9,I*(19+K*13),19,639);
        if(Props[13].Mesh) for(int K=0;K<10;++K) Put(13,I*(17+K*9),HeightAt(I*(17+K*9),419),419);
    }
    if(!S.Camp) for (float X : {-93.f,-62.f,-28.f,-11.f,21.f,41.f,69.f,98.f})
        Put(8,X,HeightAt(X,417),417);
    for(auto& L:S.Ladders)
    {
        Put(0,L.X,HeightAt(L.X,L.Z)+(1-L.Raise)*(L.Recover>0?.15f:1.37f),L.Z,0,L.Raise*1.1605f);
        Put(8,L.X+5,HeightAt(L.X-4,L.Z-5),L.Z-5);
    }
    Put(3,179,HeightAt(179,S.RamZ),S.RamZ,S.RamZ>727?1.57f:0);
    Put(S.Flag>=1?8:9,2,11,688);
    if(S.BoltLife>0) Put(16,S.Bolt.X,S.Bolt.Y,S.Bolt.Z,-FMath::Atan2(S.BoltV.X,S.BoltV.Z),FMath::Asin(S.BoltV.Unit().Y));
    for(auto& E:S.People) if(E.Status<2) Put(11,E.P.X,E.P.Y,E.P.Z,E.Group*.19f);
    if(S.Stage>=6 && !S.Family) { Put(11,S.Rider.X,S.Rider.Y,S.Rider.Z); Put(9,S.Rider.X+.5f,S.Rider.Y,S.Rider.Z); }
    auto Horse=[&](FVec P,float H,float Rate){
        Put(4,P.X,P.Y,P.Z,-H);
        for(int A:{-1,1}) for(int C:{-1,1})
        {
            float X=.21f*A,Z=.61f*C;
            Put(5,P.X+X*FMath::Cos(H)+Z*FMath::Sin(H),P.Y+1.05f,P.Z-X*FMath::Sin(H)+Z*FMath::Cos(H),-H,.53f*Rate*A*C*FMath::Sin(Clock*13+P.X));
        }
    };
    if(!Cavalry->Horsemen()) for(int I=300;I<360;++I) if(!Sim->Out[I] && !Sim->Dead[I]) Horse({Sim->X[I],Sim->Y[I],Sim->Z[I]},Sim->Yaw[I],S.Charge?1:.07f);
    // Each contact stays on its rung during the support half of the cycle.
    auto Climber=[&](int I){
        if(!S.Climbing(I) || Sim->Out[I]) return;
        auto& F=S.Feet[I];
        const float X=S.Ladders[F.File].X;
        const float U=FMath::Min(1.f,F.Rung/.88f)*8.73f;
        auto Rung=[&](float Along){return FVec{X,11+.9165f*Along,628+.399f*Along};};
        FVec Root=Rung(U)+FVec{0,0,-.31f+1.72f*FMath::Clamp((F.Rung-.88f)/.12f,0.f,1.f)};
        const bool First=I==Sim->Player && bFirstPerson && !bDemo;
        if(!First) Put(22,X,Root.Y,Root.Z+.31f,0,-.29f);
        auto Segment=[&](FVec A,FVec B){
            FVector D=At(B)-At(A);
            Props[23].Add(At(A),V,FQuat::FindBetweenNormals(FVector::UpVector,D.GetSafeNormal()),FVector(1,1,D.Size()*.01));
        };
        for(int Side:{-1,1}) for(int Arm=0;Arm<2;++Arm)
        {
            float Shift=((Side==1)^bool(Arm))?.36f:0;
            float N=(U+Shift)/.72f;
            float W=FMath::SmoothStep(.40f,.98f,FMath::Frac(N));
            float Index=(FMath::FloorToFloat(N)+W)*.72f-Shift+(Arm?1.8f:.36f);
            auto Tip=Rung(Index)+FVec{Side*(Arm?.35f:.19f),.09f,-.18f*FMath::Sin(W*UE_PI)};
            FVec Base=Root+FVec{Side*(Arm?.19f:.14f),Arm?1.36f:.84f,Arm?.68f:.54f};
            FVec Bend=(Base+Tip)*.5f+FVec{Side*(Arm?.14f:.04f),Arm?-.13f:.14f,Arm?-.15f:.16f};
            Segment(Base,Bend); Segment(Bend,Tip);
        }
    };
    for(int I:S.Active) Climber(I);
    Climber(Sim->Player);
    if(S.Mounted && Fighter && !Cavalry->Horsemen()) Horse(Fighter->Pos,Fighter->Yaw,Fighter->Amp);
    for(auto& P:Props) if(P.Mesh) P.Flush();
    for(int I=0;I<2;++I)
    {
        const auto& Flight=S.Sky[3-I]; const auto& R=DragonRigs[I];
        float Row=R.Clip(I?TEXT("Glide"):TEXT("Fly")).Row(I?0.f:FMath::Frac(Clock*.8f));
        float Data[6]={Row,Row,0,0,0,float(I)};
        for(int Q=0;Q<3;++Q)
        {
            auto& P=ExtraMount[I][Q];
            if(Flight.Flying || (I && Q!=2)) P.Add(At(Flight.At),Data,FQuat(FVector::UpVector,-Flight.Heading),I?FVector(.64,.64,.47):FVector(.88));
            P.Flush();
        }
    }
}
