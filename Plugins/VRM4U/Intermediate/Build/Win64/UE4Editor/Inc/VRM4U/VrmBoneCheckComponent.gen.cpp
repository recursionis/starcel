// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4U/Public/VrmBoneCheckComponent.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeVrmBoneCheckComponent() {}
// Cross Module References
	VRM4U_API UFunction* Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature();
	VRM4U_API UClass* Z_Construct_UClass_UVrmBoneCheckComponent();
	VRM4U_API UClass* Z_Construct_UClass_UVrmBoneCheckComponent_NoRegister();
	ENGINE_API UClass* Z_Construct_UClass_USceneComponent();
	UPackage* Z_Construct_UPackage__Script_VRM4U();
// End Cross Module References
	struct Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Function_MetaDataParams[];
#endif
		static const UE4CodeGen_Private::FFunctionParams FuncParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics::Function_MetaDataParams[] = {
		{ "ModuleRelativePath", "Public/VrmBoneCheckComponent.h" },
	};
#endif
	const UE4CodeGen_Private::FFunctionParams Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics::FuncParams = { (UObject*(*)())Z_Construct_UClass_UVrmBoneCheckComponent, nullptr, "VrmBoneCheckDelegate__DelegateSignature", nullptr, nullptr, 0, nullptr, 0, RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x00130000, 0, 0, METADATA_PARAMS(Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics::Function_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics::Function_MetaDataParams)) };
	UFunction* Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature()
	{
		static UFunction* ReturnFunction = nullptr;
		if (!ReturnFunction)
		{
			UE4CodeGen_Private::ConstructUFunction(ReturnFunction, Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature_Statics::FuncParams);
		}
		return ReturnFunction;
	}
	void UVrmBoneCheckComponent::StaticRegisterNativesUVrmBoneCheckComponent()
	{
	}
	UClass* Z_Construct_UClass_UVrmBoneCheckComponent_NoRegister()
	{
		return UVrmBoneCheckComponent::StaticClass();
	}
	struct Z_Construct_UClass_UVrmBoneCheckComponent_Statics
	{
		static UObject* (*const DependentSingletons[])();
#if WITH_EDITOR
		static const FClassFunctionLinkInfo FuncInfo[];
#endif //WITH_EDITOR
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Class_MetaDataParams[];
#endif
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_OnBoneTransform_MetaData[];
#endif
		static const UE4CodeGen_Private::FMulticastDelegatePropertyParams NewProp_OnBoneTransform;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const FCppClassTypeInfoStatic StaticCppClassTypeInfo;
		static const UE4CodeGen_Private::FClassParams ClassParams;
	};
	UObject* (*const Z_Construct_UClass_UVrmBoneCheckComponent_Statics::DependentSingletons[])() = {
		(UObject* (*)())Z_Construct_UClass_USceneComponent,
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
	};
#if WITH_EDITOR
	const FClassFunctionLinkInfo Z_Construct_UClass_UVrmBoneCheckComponent_Statics::FuncInfo[] = {
		{ &Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature, "VrmBoneCheckDelegate__DelegateSignature" }, // 3742550020
	};
#endif //WITH_EDITOR
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmBoneCheckComponent_Statics::Class_MetaDataParams[] = {
		{ "BlueprintSpawnableComponent", "" },
		{ "BlueprintType", "true" },
		{ "HideCategories", "Trigger PhysicsVolume" },
		{ "IncludePath", "VrmBoneCheckComponent.h" },
		{ "IsBlueprintBase", "true" },
		{ "ModuleRelativePath", "Public/VrmBoneCheckComponent.h" },
	};
#endif
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrmBoneCheckComponent_Statics::NewProp_OnBoneTransform_MetaData[] = {
		{ "ModuleRelativePath", "Public/VrmBoneCheckComponent.h" },
	};
#endif
	const UE4CodeGen_Private::FMulticastDelegatePropertyParams Z_Construct_UClass_UVrmBoneCheckComponent_Statics::NewProp_OnBoneTransform = { "OnBoneTransform", nullptr, (EPropertyFlags)0x0010000010080000, UE4CodeGen_Private::EPropertyGenFlags::InlineMulticastDelegate, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(UVrmBoneCheckComponent, OnBoneTransform), Z_Construct_UDelegateFunction_UVrmBoneCheckComponent_VrmBoneCheckDelegate__DelegateSignature, METADATA_PARAMS(Z_Construct_UClass_UVrmBoneCheckComponent_Statics::NewProp_OnBoneTransform_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmBoneCheckComponent_Statics::NewProp_OnBoneTransform_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UClass_UVrmBoneCheckComponent_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrmBoneCheckComponent_Statics::NewProp_OnBoneTransform,
	};
	const FCppClassTypeInfoStatic Z_Construct_UClass_UVrmBoneCheckComponent_Statics::StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UVrmBoneCheckComponent>::IsAbstract,
	};
	const UE4CodeGen_Private::FClassParams Z_Construct_UClass_UVrmBoneCheckComponent_Statics::ClassParams = {
		&UVrmBoneCheckComponent::StaticClass,
		"Engine",
		&StaticCppClassTypeInfo,
		DependentSingletons,
		IF_WITH_EDITOR(FuncInfo, nullptr),
		Z_Construct_UClass_UVrmBoneCheckComponent_Statics::PropPointers,
		nullptr,
		UE_ARRAY_COUNT(DependentSingletons),
		IF_WITH_EDITOR(UE_ARRAY_COUNT(FuncInfo), 0),
		UE_ARRAY_COUNT(Z_Construct_UClass_UVrmBoneCheckComponent_Statics::PropPointers),
		0,
		0x00B000A4u,
		METADATA_PARAMS(Z_Construct_UClass_UVrmBoneCheckComponent_Statics::Class_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UClass_UVrmBoneCheckComponent_Statics::Class_MetaDataParams))
	};
	UClass* Z_Construct_UClass_UVrmBoneCheckComponent()
	{
		static UClass* OuterClass = nullptr;
		if (!OuterClass)
		{
			UE4CodeGen_Private::ConstructUClass(OuterClass, Z_Construct_UClass_UVrmBoneCheckComponent_Statics::ClassParams);
		}
		return OuterClass;
	}
	IMPLEMENT_CLASS(UVrmBoneCheckComponent, 400039069);
	template<> VRM4U_API UClass* StaticClass<UVrmBoneCheckComponent>()
	{
		return UVrmBoneCheckComponent::StaticClass();
	}
	static FCompiledInDefer Z_CompiledInDefer_UClass_UVrmBoneCheckComponent(Z_Construct_UClass_UVrmBoneCheckComponent, &UVrmBoneCheckComponent::StaticClass, TEXT("/Script/VRM4U"), TEXT("UVrmBoneCheckComponent"), false, nullptr, nullptr, nullptr);
	DEFINE_VTABLE_PTR_HELPER_CTOR(UVrmBoneCheckComponent);
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
