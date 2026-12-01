// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "VRM4U/Public/Vrm1LicenseObject.h"
#ifdef _MSC_VER
#pragma warning (push)
#pragma warning (disable : 4883)
#endif
PRAGMA_DISABLE_DEPRECATION_WARNINGS
void EmptyLinkFunctionForGeneratedCodeVrm1LicenseObject() {}
// Cross Module References
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FLicenseBoolDataPair();
	UPackage* Z_Construct_UPackage__Script_VRM4U();
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FLicenseStringDataArray();
	VRM4U_API UScriptStruct* Z_Construct_UScriptStruct_FLicenseStringDataPair();
	VRM4U_API UClass* Z_Construct_UClass_UVrm1LicenseObject_NoRegister();
	VRM4U_API UClass* Z_Construct_UClass_UVrm1LicenseObject();
	COREUOBJECT_API UClass* Z_Construct_UClass_UObject();
	ENGINE_API UClass* Z_Construct_UClass_UTexture2D_NoRegister();
// End Cross Module References
class UScriptStruct* FLicenseBoolDataPair::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FLicenseBoolDataPair_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FLicenseBoolDataPair, Z_Construct_UPackage__Script_VRM4U(), TEXT("LicenseBoolDataPair"), sizeof(FLicenseBoolDataPair), Get_Z_Construct_UScriptStruct_FLicenseBoolDataPair_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FLicenseBoolDataPair>()
{
	return FLicenseBoolDataPair::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FLicenseBoolDataPair(FLicenseBoolDataPair::StaticStruct, TEXT("/Script/VRM4U"), TEXT("LicenseBoolDataPair"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFLicenseBoolDataPair
{
	FScriptStruct_VRM4U_StaticRegisterNativesFLicenseBoolDataPair()
	{
		UScriptStruct::DeferCppStructOps<FLicenseBoolDataPair>(FName(TEXT("LicenseBoolDataPair")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFLicenseBoolDataPair;
	struct Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_key_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_key;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_value_MetaData[];
#endif
		static void NewProp_value_SetBit(void* Obj);
		static const UE4CodeGen_Private::FBoolPropertyParams NewProp_value;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::Struct_MetaDataParams[] = {
		{ "AutoExpandCategories", "License" },
		{ "BlueprintType", "true" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	void* Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FLicenseBoolDataPair>();
	}
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_key_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_key = { "key", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FLicenseBoolDataPair, key), METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_key_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_key_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	void Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value_SetBit(void* Obj)
	{
		((FLicenseBoolDataPair*)Obj)->value = 1;
	}
	const UE4CodeGen_Private::FBoolPropertyParams Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value = { "value", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Bool | UE4CodeGen_Private::EPropertyGenFlags::NativeBool, RF_Public|RF_Transient|RF_MarkAsNative, 1, sizeof(bool), sizeof(FLicenseBoolDataPair), &Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value_SetBit, METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_key,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::NewProp_value,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		nullptr,
		&NewStructOps,
		"LicenseBoolDataPair",
		sizeof(FLicenseBoolDataPair),
		alignof(FLicenseBoolDataPair),
		Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000001),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FLicenseBoolDataPair()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FLicenseBoolDataPair_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("LicenseBoolDataPair"), sizeof(FLicenseBoolDataPair), Get_Z_Construct_UScriptStruct_FLicenseBoolDataPair_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FLicenseBoolDataPair_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FLicenseBoolDataPair_Hash() { return 2175006544U; }
class UScriptStruct* FLicenseStringDataArray::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataArray_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FLicenseStringDataArray, Z_Construct_UPackage__Script_VRM4U(), TEXT("LicenseStringDataArray"), sizeof(FLicenseStringDataArray), Get_Z_Construct_UScriptStruct_FLicenseStringDataArray_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FLicenseStringDataArray>()
{
	return FLicenseStringDataArray::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FLicenseStringDataArray(FLicenseStringDataArray::StaticStruct, TEXT("/Script/VRM4U"), TEXT("LicenseStringDataArray"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataArray
{
	FScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataArray()
	{
		UScriptStruct::DeferCppStructOps<FLicenseStringDataArray>(FName(TEXT("LicenseStringDataArray")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataArray;
	struct Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_key_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_key;
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_value_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_value_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_value;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::Struct_MetaDataParams[] = {
		{ "AutoExpandCategories", "License" },
		{ "BlueprintType", "true" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	void* Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FLicenseStringDataArray>();
	}
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_key_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_key = { "key", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FLicenseStringDataArray, key), METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_key_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_key_MetaData)) };
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value_Inner = { "value", nullptr, (EPropertyFlags)0x0000000000020000, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value = { "value", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FLicenseStringDataArray, value), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_key,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::NewProp_value,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		nullptr,
		&NewStructOps,
		"LicenseStringDataArray",
		sizeof(FLicenseStringDataArray),
		alignof(FLicenseStringDataArray),
		Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000001),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FLicenseStringDataArray()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataArray_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("LicenseStringDataArray"), sizeof(FLicenseStringDataArray), Get_Z_Construct_UScriptStruct_FLicenseStringDataArray_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FLicenseStringDataArray_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataArray_Hash() { return 1920906806U; }
class UScriptStruct* FLicenseStringDataPair::StaticStruct()
{
	static class UScriptStruct* Singleton = NULL;
	if (!Singleton)
	{
		extern VRM4U_API uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataPair_Hash();
		Singleton = GetStaticStruct(Z_Construct_UScriptStruct_FLicenseStringDataPair, Z_Construct_UPackage__Script_VRM4U(), TEXT("LicenseStringDataPair"), sizeof(FLicenseStringDataPair), Get_Z_Construct_UScriptStruct_FLicenseStringDataPair_Hash());
	}
	return Singleton;
}
template<> VRM4U_API UScriptStruct* StaticStruct<FLicenseStringDataPair>()
{
	return FLicenseStringDataPair::StaticStruct();
}
static FCompiledInDeferStruct Z_CompiledInDeferStruct_UScriptStruct_FLicenseStringDataPair(FLicenseStringDataPair::StaticStruct, TEXT("/Script/VRM4U"), TEXT("LicenseStringDataPair"), false, nullptr, nullptr);
static struct FScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataPair
{
	FScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataPair()
	{
		UScriptStruct::DeferCppStructOps<FLicenseStringDataPair>(FName(TEXT("LicenseStringDataPair")));
	}
} ScriptStruct_VRM4U_StaticRegisterNativesFLicenseStringDataPair;
	struct Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics
	{
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Struct_MetaDataParams[];
#endif
		static void* NewStructOps();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_key_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_key;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_value_MetaData[];
#endif
		static const UE4CodeGen_Private::FStrPropertyParams NewProp_value;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const UE4CodeGen_Private::FStructParams ReturnStructParams;
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::Struct_MetaDataParams[] = {
		{ "AutoExpandCategories", "License" },
		{ "BlueprintType", "true" },
		{ "Comment", "/**\n * \n */" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	void* Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewStructOps()
	{
		return (UScriptStruct::ICppStructOps*)new UScriptStruct::TCppStructOps<FLicenseStringDataPair>();
	}
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_key_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_key = { "key", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FLicenseStringDataPair, key), METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_key_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_key_MetaData)) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_value_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FStrPropertyParams Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_value = { "value", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Str, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(FLicenseStringDataPair, value), METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_value_MetaData, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_value_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_key,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::NewProp_value,
	};
	const UE4CodeGen_Private::FStructParams Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::ReturnStructParams = {
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
		nullptr,
		&NewStructOps,
		"LicenseStringDataPair",
		sizeof(FLicenseStringDataPair),
		alignof(FLicenseStringDataPair),
		Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::PropPointers,
		UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::PropPointers),
		RF_Public|RF_Transient|RF_MarkAsNative,
		EStructFlags(0x00000001),
		METADATA_PARAMS(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::Struct_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::Struct_MetaDataParams))
	};
	UScriptStruct* Z_Construct_UScriptStruct_FLicenseStringDataPair()
	{
#if WITH_HOT_RELOAD
		extern uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataPair_Hash();
		UPackage* Outer = Z_Construct_UPackage__Script_VRM4U();
		static UScriptStruct* ReturnStruct = FindExistingStructIfHotReloadOrDynamic(Outer, TEXT("LicenseStringDataPair"), sizeof(FLicenseStringDataPair), Get_Z_Construct_UScriptStruct_FLicenseStringDataPair_Hash(), false);
#else
		static UScriptStruct* ReturnStruct = nullptr;
#endif
		if (!ReturnStruct)
		{
			UE4CodeGen_Private::ConstructUScriptStruct(ReturnStruct, Z_Construct_UScriptStruct_FLicenseStringDataPair_Statics::ReturnStructParams);
		}
		return ReturnStruct;
	}
	uint32 Get_Z_Construct_UScriptStruct_FLicenseStringDataPair_Hash() { return 1590605268U; }
	void UVrm1LicenseObject::StaticRegisterNativesUVrm1LicenseObject()
	{
	}
	UClass* Z_Construct_UClass_UVrm1LicenseObject_NoRegister()
	{
		return UVrm1LicenseObject::StaticClass();
	}
	struct Z_Construct_UClass_UVrm1LicenseObject_Statics
	{
		static UObject* (*const DependentSingletons[])();
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam Class_MetaDataParams[];
#endif
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_thumbnail_MetaData[];
#endif
		static const UE4CodeGen_Private::FObjectPropertyParams NewProp_thumbnail;
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_LicenseString_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_LicenseString_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_LicenseString;
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_LicenseStringArray_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_LicenseStringArray_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_LicenseStringArray;
		static const UE4CodeGen_Private::FStructPropertyParams NewProp_LicenseBool_Inner;
#if WITH_METADATA
		static const UE4CodeGen_Private::FMetaDataPairParam NewProp_LicenseBool_MetaData[];
#endif
		static const UE4CodeGen_Private::FArrayPropertyParams NewProp_LicenseBool;
		static const UE4CodeGen_Private::FPropertyParamsBase* const PropPointers[];
		static const FCppClassTypeInfoStatic StaticCppClassTypeInfo;
		static const UE4CodeGen_Private::FClassParams ClassParams;
	};
	UObject* (*const Z_Construct_UClass_UVrm1LicenseObject_Statics::DependentSingletons[])() = {
		(UObject* (*)())Z_Construct_UClass_UObject,
		(UObject* (*)())Z_Construct_UPackage__Script_VRM4U,
	};
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrm1LicenseObject_Statics::Class_MetaDataParams[] = {
		{ "AutoExpandCategories", "License" },
		{ "BlueprintType", "true" },
		{ "IncludePath", "Vrm1LicenseObject.h" },
		{ "IsBlueprintBase", "true" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_thumbnail_MetaData[] = {
		{ "Category", "Information" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FObjectPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_thumbnail = { "thumbnail", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Object, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(UVrm1LicenseObject, thumbnail), Z_Construct_UClass_UTexture2D_NoRegister, METADATA_PARAMS(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_thumbnail_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_thumbnail_MetaData)) };
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString_Inner = { "LicenseString", nullptr, (EPropertyFlags)0x0000000000020000, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, Z_Construct_UScriptStruct_FLicenseStringDataPair, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString = { "LicenseString", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(UVrm1LicenseObject, LicenseString), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString_MetaData)) };
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray_Inner = { "LicenseStringArray", nullptr, (EPropertyFlags)0x0000000000020000, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, Z_Construct_UScriptStruct_FLicenseStringDataArray, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray = { "LicenseStringArray", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(UVrm1LicenseObject, LicenseStringArray), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray_MetaData)) };
	const UE4CodeGen_Private::FStructPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool_Inner = { "LicenseBool", nullptr, (EPropertyFlags)0x0000000000020000, UE4CodeGen_Private::EPropertyGenFlags::Struct, RF_Public|RF_Transient|RF_MarkAsNative, 1, 0, Z_Construct_UScriptStruct_FLicenseBoolDataPair, METADATA_PARAMS(nullptr, 0) };
#if WITH_METADATA
	const UE4CodeGen_Private::FMetaDataPairParam Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool_MetaData[] = {
		{ "Category", "License" },
		{ "ModuleRelativePath", "Public/Vrm1LicenseObject.h" },
	};
#endif
	const UE4CodeGen_Private::FArrayPropertyParams Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool = { "LicenseBool", nullptr, (EPropertyFlags)0x0010000000020015, UE4CodeGen_Private::EPropertyGenFlags::Array, RF_Public|RF_Transient|RF_MarkAsNative, 1, STRUCT_OFFSET(UVrm1LicenseObject, LicenseBool), EArrayPropertyFlags::None, METADATA_PARAMS(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool_MetaData, UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool_MetaData)) };
	const UE4CodeGen_Private::FPropertyParamsBase* const Z_Construct_UClass_UVrm1LicenseObject_Statics::PropPointers[] = {
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_thumbnail,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseString,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseStringArray,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool_Inner,
		(const UE4CodeGen_Private::FPropertyParamsBase*)&Z_Construct_UClass_UVrm1LicenseObject_Statics::NewProp_LicenseBool,
	};
	const FCppClassTypeInfoStatic Z_Construct_UClass_UVrm1LicenseObject_Statics::StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UVrm1LicenseObject>::IsAbstract,
	};
	const UE4CodeGen_Private::FClassParams Z_Construct_UClass_UVrm1LicenseObject_Statics::ClassParams = {
		&UVrm1LicenseObject::StaticClass,
		nullptr,
		&StaticCppClassTypeInfo,
		DependentSingletons,
		nullptr,
		Z_Construct_UClass_UVrm1LicenseObject_Statics::PropPointers,
		nullptr,
		UE_ARRAY_COUNT(DependentSingletons),
		0,
		UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::PropPointers),
		0,
		0x001000A0u,
		METADATA_PARAMS(Z_Construct_UClass_UVrm1LicenseObject_Statics::Class_MetaDataParams, UE_ARRAY_COUNT(Z_Construct_UClass_UVrm1LicenseObject_Statics::Class_MetaDataParams))
	};
	UClass* Z_Construct_UClass_UVrm1LicenseObject()
	{
		static UClass* OuterClass = nullptr;
		if (!OuterClass)
		{
			UE4CodeGen_Private::ConstructUClass(OuterClass, Z_Construct_UClass_UVrm1LicenseObject_Statics::ClassParams);
		}
		return OuterClass;
	}
	IMPLEMENT_CLASS(UVrm1LicenseObject, 3907853092);
	template<> VRM4U_API UClass* StaticClass<UVrm1LicenseObject>()
	{
		return UVrm1LicenseObject::StaticClass();
	}
	static FCompiledInDefer Z_CompiledInDefer_UClass_UVrm1LicenseObject(Z_Construct_UClass_UVrm1LicenseObject, &UVrm1LicenseObject::StaticClass, TEXT("/Script/VRM4U"), TEXT("UVrm1LicenseObject"), false, nullptr, nullptr, nullptr);
	DEFINE_VTABLE_PTR_HELPER_CTOR(UVrm1LicenseObject);
PRAGMA_ENABLE_DEPRECATION_WARNINGS
#ifdef _MSC_VER
#pragma warning (pop)
#endif
