// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4U/Public/VrmPoseableMeshComponent.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeVrmPoseableMeshComponent() {}
// Cross Module References
	VRM4U_API UClass* Z_Construct_UClass_UVrmPoseableMeshComponent_NoRegister();
	VRM4U_API UClass* Z_Construct_UClass_UVrmPoseableMeshComponent();
	ENGINE_API UClass* Z_Construct_UClass_UPoseableMeshComponent();
	UPackage* Z_Construct_UPackage__Script_VRM4U();
	ENGINE_API UClass* Z_Construct_UClass_USkeletalMeshComponent_NoRegister();
// End Cross Module References
	DEFINE_FUNCTION(UVrmPoseableMeshComponent::execVRMCopyPoseAndMorphFromSkeletalComponent)
	{
		P_GET_OBJECT(USkeletalMeshComponent,Z_Param_InComponentToCopy);
		P_FINISH;
		P_NATIVE_BEGIN;
		P_THIS->VRMCopyPoseAndMorphFromSkeletalComponent(Z_Param_InComponentToCopy);
		P_NATIVE_END;
	}
	static FName NAME_UVrmPoseableMeshComponent_Init = FName(TEXT("Init"));
	void UVrmPoseableMeshComponent::Init()
	{
		ProcessEvent(FindFunctionChecked(NAME_UVrmPoseableMeshComponent_Init),NULL);
	}
	void UVrmPoseableMeshComponent::StaticRegisterNativesUVrmPoseableMeshComponent()
	{
		UClass* Class = UVrmPoseableMeshComponent::StaticClass();
		static const FNameNativePtrPair Funcs[] = {
			{ "VRMCopyPoseAndMorphFromSkeletalComponent", &UVrmPoseableMeshComponent::execVRMCopyPoseAndMorphFromSkeletalComponent },
		};
		FNativeFunctionRegistrar::RegisterFunctions(Class, Funcs, UE_ARRAY_COUNT(Funcs));
	}
	struct Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Function_MetaDataParams[];
#endif
		static const UE4CodeGen_Private::FFunctionParams FuncParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics::Function_MetaDataParams[] = {
		{ "Category", "VRM4U" },
		{ "ModuleRelativePath", "Public/VrmPoseableMeshComponent.h" },
	};
#endif
	const UE4CodeGen_Private::FFunctionParams Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics::FuncParams = { (UObject*(*)())Z_Construct_UClass_UVrmPoseableMeshComponent, nullptr, "Init", nullptr, nullptr, 0, nullptr, 0, RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x08020800, 0, 0, METADATA_PARAMS(Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics::Function_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics::Function_MetaDataParams)) };
	UFunction* Z_Construct_UFunction_UVrmPoseableMeshComponent_Init()
	{
		static UFunction* ReturnFunction = nullptr;
		if (!ReturnFunction)
		{
			UE4CodeGen_Private::ConstructUFunction(ReturnFunction, Z_Construct_UFunction_UVrmPoseableMeshComponent_Init_Statics::FuncParams);
		}
		return ReturnFunction;
	}
	struct Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics
	{
		struct VrmPoseableMeshComponent_eventVRMCopyPoseAndMorphFromSkeletalComponent_Parms
		{
			USkeletalMeshComponent* InComponentToCopy;
		};
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_InComponentToCopy_MetaData[];
#endif
		static const UE4CodeGen_Private::FObjectPropertyParams NewProp_InComponentToCopy;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Function_MetaDataParams[];
#endif
		static const UE4CodeGen_Private::FFunctionParams FuncParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::NewProp_InComponentToCopy_MetaData[] = {
		{ "EditInline", "true" },
	};
#endif
	const UE4CodeGen_Private::FObjectPropertyParams Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::NewProp_InComponentToCopy = { "InComponentToCopy", nullptr, (EPropertyFlags)0x0010000000080080, UE4CodeGen_Private::EPropertyGenFlags::Object, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(VrmPoseableMeshComponent_eventVRMCopyPoseAndMorphFromSkeletalComponent_Parms, InComponentToCopy), Z_Construct_UClass_USkeletalMeshComponent_NoRegister, METADATA_PARAMS(Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::NewProp_InComponentToCopy_MetaData, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::NewProp_InComponentToCopy_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::NewProp_InComponentToCopy,
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::Function_MetaDataParams[] = {
		{ "Category", "Components|PoseableMesh" },
		{ "ModuleRelativePath", "Public/VrmPoseableMeshComponent.h" },
	};
#endif
	const UE4CodeGen_Private::FFunctionParams Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::FuncParams = { (UObject*(*)())Z_Construct_UClass_UVrmPoseableMeshComponent, nullptr, "VRMCopyPoseAndMorphFromSkeletalComponent", nullptr, nullptr, sizeof(VrmPoseableMeshComponent_eventVRMCopyPoseAndMorphFromSkeletalComponent_Parms), Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::PropPointers, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::PropPointers), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04020401, 0, 0, METADATA_PARAMS(Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::Function_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::Function_MetaDataParams)) };
	UFunction* Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent()
	{
		static UFunction* ReturnFunction = nullptr;
		if (!ReturnFunction)
		{
			UE4CodeGen_Private::ConstructUFunction(ReturnFunction, Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent_Statics::FuncParams);
		}
		return ReturnFunction;
	}
	UClass* Z_Construct_UClass_UVrmPoseableMeshComponent_NoRegister()
	{
		return UVrmPoseableMeshComponent::StaticClass();
	}
	struct Z_Construct_UClass_UVrmPoseableMeshComponent_Statics
	{
		static UObject* (*const DependentSingletons[])();
		static const FClassFunctionLinkInfo FuncInfo[];
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Class_MetaDataParams[];
#endif
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_bUseParentAsLeader_MetaData[];
#endif
		static void NewProp_bUseParentAsLeader_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_bUseParentAsLeader;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_bUseDefaultMaterial_MetaData[];
#endif
		static void NewProp_bUseDefaultMaterial_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_bUseDefaultMaterial;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const FCppClassTypeInfoStatic StaticCppClassTypeInfo;
		static const UE4CodeGen_Private::FClassParams ClassParams;
	};
	UObject* (*const Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::DependentSingletons[])() = {
		(UObject* (*)())Z_Construct_UClass_UPoseableMeshComponent,
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
	};
	const FClassFunctionLinkInfo Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::FuncInfo[] = {
		{ &Z_Construct_UFunction_UVrmPoseableMeshComponent_Init, "Init" }, // 1746180981
		{ &Z_Construct_UFunction_UVrmPoseableMeshComponent_VRMCopyPoseAndMorphFromSkeletalComponent, "VRMCopyPoseAndMorphFromSkeletalComponent" }, // 415230538
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::Class_MetaDataParams[] = {
		{ "BlueprintSpawnableComponent", "" },
		{ "BlueprintType", "true" },
		{ "Comment", "/**\n * \n */" },
		{ "HideCategories", "Object Physics Object Mobility Trigger" },
		{ "IncludePath", "VrmPoseableMeshComponent.h" },
		{ "IsBlueprintBase", "true" },
		{ "ModuleRelativePath", "Public/VrmPoseableMeshComponent.h" },
	};
#endif
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader_MetaData[] = {
		{ "Category", "VRM4U" },
		{ "ModuleRelativePath", "Public/VrmPoseableMeshComponent.h" },
	};
#endif
	void Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader_SetBit(void* Obj)
	{
		((UVrmPoseableMeshComponent*)Obj)->bUseParentAsLeader = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader = { "bUseParentAsLeader", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(UVrmPoseableMeshComponent), &Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader_SetBit, METADATA_PARAMS(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial_MetaData[] = {
		{ "Category", "VRM4U" },
		{ "ModuleRelativePath", "Public/VrmPoseableMeshComponent.h" },
	};
#endif
	void Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial_SetBit(void* Obj)
	{
		((UVrmPoseableMeshComponent*)Obj)->bUseDefaultMaterial = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial = { "bUseDefaultMaterial", nullptr, (EPropertyFlags)0x0010000000000005, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(UVrmPoseableMeshComponent), &Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial_SetBit, METADATA_PARAMS(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseParentAsLeader,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::NewProp_bUseDefaultMaterial,
	};
	const FCppClassTypeInfoStatic Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UVrmPoseableMeshComponent>::IsAbstract,
	};
	const UE4CodeGen_Private::FClassParams Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::ClassParams = {
		&UVrmPoseableMeshComponent::StaticClass,
		"Engine",
		&StaticCppClassTypeInfo,
		DependentSingletons,
		FuncInfo,
		Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::PropPointers,
		nullptr,
		UE_ARRAY_COUNT(DependentSingletons),
		UE_ARRAY_COUNT(FuncInfo),
		UE_ARRAY_COUNT(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::PropPointers),
		0,
		0x00B010A4u,
		METADATA_PARAMS(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::Class_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::Class_MetaDataParams))
	};
	UClass* Z_Construct_UClass_UVrmPoseableMeshComponent()
	{
		static UClass* OuterClass = nullptr;
		if (!OuterClass)
		{
			UE4CodeGen_Private::ConstructUClass(OuterClass, Z_Construct_UClass_UVrmPoseableMeshComponent_Statics::ClassParams);
		}
		return OuterClass;
	}
	IMPLEMENT_CLASS(UVrmPoseableMeshComponent, 1099824768);
	template<> VRM4U_API UClass* StaticClass<UVrmPoseableMeshComponent>()
	{
		return UVrmPoseableMeshComponent::StaticClass();
	}
	static FCompiledInDefer Z_CompiledInDefer_UClass_UVrmPoseableMeshComponent(Z_Construct_UClass_UVrmPoseableMeshComponent, &UVrmPoseableMeshComponent::StaticClass, TEXT("/Script/VRM4U"), TEXT("UVrmPoseableMeshComponent"), false, nullptr, nullptr, nullptr);
	DEFINE_VTABLE_PTR_HELPER_CTOR(UVrmPoseableMeshComponent);
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
