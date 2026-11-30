#pragma once
#include "IConcurrentSet.hpp"
#include <memory>
#include <shared_mutex>

class ConcurrentBST final : public IConcurrentSet {
    struct Node {
        int key;
        std::unique_ptr<Node> left, right;
        explicit Node(int k) : key(k) {}
    };
    std::unique_ptr<Node> root_;
    std::size_t count_ = 0;
    mutable std::shared_mutex mutex_;
public:
    ~ConcurrentBST() override;
    bool contains(int key) const override;
    bool insert(int key) override;
    bool remove(int key) override;
    std::size_t size() const override;
    bool validate() const override;
};
