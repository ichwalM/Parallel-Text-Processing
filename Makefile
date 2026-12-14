CXX = g++
MPICXX = mpic++
CXXFLAGS = -O2 -std=c++17 -Wall -Wextra -Wpedantic

.PHONY: all test clean
all: build/serial build/openmp build/mpi_wordcount
build:
	mkdir -p build
build/serial: src/serial.cpp src/wordcount.hpp | build
	$(CXX) $(CXXFLAGS) $< -o $@
build/openmp: src/openmp.cpp src/wordcount.hpp | build
	$(CXX) $(CXXFLAGS) -fopenmp $< -o $@
build/mpi_wordcount: src/mpi_wordcount.cpp src/wordcount.hpp | build
	$(MPICXX) $(CXXFLAGS) -DOMPI_SKIP_MPICXX=1 $< -o $@
test: all
	python3 tests/test_wordcount.py
clean:
	rm -f build/serial build/openmp build/mpi_wordcount
