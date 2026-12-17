cmake_minimum_required(VERSION 3.16)

project(call_analysis VERSION 0.1.0 LANGUAGES C)

add_library(call_analysis SHARED
    src/call_analysis.c
)

set_target_properties(call_analysis PROPERTIES WINDOWS_EXPORT_ALL_SYMBOLS ON)

target_include_directories(call_analysis
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<INSTALL_INTERFACE:include>
)

target_compile_features(call_analysis PUBLIC c_std_11)

if(MSVC)
    target_compile_options(call_analysis PRIVATE /W4)
else()
    target_compile_options(call_analysis PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_executable(call_analysis_example examples/basic_example.c)
target_link_libraries(call_analysis_example PRIVATE call_analysis)
target_compile_features(call_analysis_example PRIVATE c_std_11)

if(MSVC)
    target_compile_options(call_analysis_example PRIVATE /W4)
else()
    target_compile_options(call_analysis_example PRIVATE -Wall -Wextra -Wpedantic)
endif()

install(TARGETS call_analysis
    ARCHIVE DESTINATION lib
    LIBRARY DESTINATION lib
    RUNTIME DESTINATION bin
)
install(FILES include/call_analysis.h DESTINATION include)
