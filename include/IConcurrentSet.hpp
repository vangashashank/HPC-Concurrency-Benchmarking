#pragma once
#include <cstddef>

class IConcurrentSet {
public:
    virtual bool contains(int key) const = 0;
    virtual bool insert(int key) = 0;
    virtual bool remove(int key) = 0;
    virtual std::size_t size() const = 0;
    virtual bool validate() const = 0;
    virtual ~IConcurrentSet() = default;
};
