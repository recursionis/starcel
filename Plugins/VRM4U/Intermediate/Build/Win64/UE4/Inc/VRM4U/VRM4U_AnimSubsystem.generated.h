// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/ObjectMacros.h"
#include "UObject/ScriptMacros.h"

PRAGMA_DISABLE_DEPRECATION_WARNINGS
 struct FTransform;
#ifdef VRM4U_VRM4U_AnimSubsystem_generated_h
#error "VRM4U_AnimSubsystem.generated.h already included, missing '#pragma once' in VRM4U_AnimSubsystem.h"
#endif
#define VRM4U_VRM4U_AnimSubsystem_generated_h

#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_15_GENERATED_BODY \
	friend struct Z_Construct_UScriptStruct_FVrmTransformData_Statics; \
	VRM4U_API static class UScriptStruct* StaticStruct();


template<> VRM4U_API UScriptStruct* StaticStruct<struct FVrmTransformData>();

#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_SPARSE_DATA
#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_RPC_WRAPPERS \
 \
	DECLARE_FUNCTION(execSetRawData); \
	DECLARE_FUNCTION(execSetBoneTransform); \
	DECLARE_FUNCTION(execGetRawdataByPort); \
	DECLARE_FUNCTION(execGetRawdataByIndex); \
	DECLARE_FUNCTION(execGetBoneByPort); \
	DECLARE_FUNCTION(execGetBoneByIndex); \
	DECLARE_FUNCTION(execClear);


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_RPC_WRAPPERS_NO_PURE_DECLS \
 \
	DECLARE_FUNCTION(execSetRawData); \
	DECLARE_FUNCTION(execSetBoneTransform); \
	DECLARE_FUNCTION(execGetRawdataByPort); \
	DECLARE_FUNCTION(execGetRawdataByIndex); \
	DECLARE_FUNCTION(execGetBoneByPort); \
	DECLARE_FUNCTION(execGetBoneByIndex); \
	DECLARE_FUNCTION(execClear);


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_INCLASS_NO_PURE_DECLS \
private: \
	static void StaticRegisterNativesUVRM4U_AnimSubsystem(); \
	friend struct Z_Construct_UClass_UVRM4U_AnimSubsystem_Statics; \
public: \
	DECLARE_CLASS(UVRM4U_AnimSubsystem, UEngineSubsystem, COMPILED_IN_FLAGS(0), CASTCLASS_None, TEXT("/Script/VRM4U"), NO_API) \
	DECLARE_SERIALIZER(UVRM4U_AnimSubsystem)


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_INCLASS \
private: \
	static void StaticRegisterNativesUVRM4U_AnimSubsystem(); \
	friend struct Z_Construct_UClass_UVRM4U_AnimSubsystem_Statics; \
public: \
	DECLARE_CLASS(UVRM4U_AnimSubsystem, UEngineSubsystem, COMPILED_IN_FLAGS(0), CASTCLASS_None, TEXT("/Script/VRM4U"), NO_API) \
	DECLARE_SERIALIZER(UVRM4U_AnimSubsystem)


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_STANDARD_CONSTRUCTORS \
	/** Standard constructor, called after all reflected properties have been initialized */ \
	NO_API UVRM4U_AnimSubsystem(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get()); \
	DEFINE_DEFAULT_OBJECT_INITIALIZER_CONSTRUCTOR_CALL(UVRM4U_AnimSubsystem) \
	DECLARE_VTABLE_PTR_HELPER_CTOR(NO_API, UVRM4U_AnimSubsystem); \
	DEFINE_VTABLE_PTR_HELPER_CTOR_CALLER(UVRM4U_AnimSubsystem); \
private: \
	/** Private move- and copy-constructors, should never be used */ \
	NO_API UVRM4U_AnimSubsystem(UVRM4U_AnimSubsystem&&); \
	NO_API UVRM4U_AnimSubsystem(const UVRM4U_AnimSubsystem&); \
public:


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_ENHANCED_CONSTRUCTORS \
	/** Standard constructor, called after all reflected properties have been initialized */ \
	NO_API UVRM4U_AnimSubsystem() { }; \
private: \
	/** Private move- and copy-constructors, should never be used */ \
	NO_API UVRM4U_AnimSubsystem(UVRM4U_AnimSubsystem&&); \
	NO_API UVRM4U_AnimSubsystem(const UVRM4U_AnimSubsystem&); \
public: \
	DECLARE_VTABLE_PTR_HELPER_CTOR(NO_API, UVRM4U_AnimSubsystem); \
	DEFINE_VTABLE_PTR_HELPER_CTOR_CALLER(UVRM4U_AnimSubsystem); \
	DEFINE_DEFAULT_CONSTRUCTOR_CALL(UVRM4U_AnimSubsystem)


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_PRIVATE_PROPERTY_OFFSET
#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_29_PROLOG
#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_GENERATED_BODY_LEGACY \
PRAGMA_DISABLE_DEPRECATION_WARNINGS \
public: \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_PRIVATE_PROPERTY_OFFSET \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_SPARSE_DATA \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_RPC_WRAPPERS \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_INCLASS \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_STANDARD_CONSTRUCTORS \
public: \
PRAGMA_ENABLE_DEPRECATION_WARNINGS


#define Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_GENERATED_BODY \
PRAGMA_DISABLE_DEPRECATION_WARNINGS \
public: \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_PRIVATE_PROPERTY_OFFSET \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_SPARSE_DATA \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_RPC_WRAPPERS_NO_PURE_DECLS \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_INCLASS_NO_PURE_DECLS \
	Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h_32_ENHANCED_CONSTRUCTORS \
private: \
PRAGMA_ENABLE_DEPRECATION_WARNINGS


template<> VRM4U_API UClass* StaticClass<class UVRM4U_AnimSubsystem>();

#undef CURRENT_FILE_ID
#define CURRENT_FILE_ID Starcel9_Plugins_VRM4U_Source_VRM4U_Public_VRM4U_AnimSubsystem_h


PRAGMA_ENABLE_DEPRECATION_WARNINGS
